import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor

from NovaApi.ExecuteAction.LocatePhone.phone_status import PHONE_ID_PREFIX, get_phone_status, ring_phone
from NovaApi.ExecuteAction.LocateTracker.location_request import get_location_data_for_device
from NovaApi.ExecuteAction.PlaySound.sound_action import play_sound
from NovaApi.ListDevices.nbe_list_devices import request_device_list
from NovaApi.query_throttle import query_throttle
from ProtoDecoders.decoder import get_device_details, parse_device_list_protobuf
from SpotApi.CreateBleDevice.create_ble_device import register_esp32
from webui import apple_findmy, config, crypto_status, demo_data, demo_mode, device_stats, settings_store
from webui.device_list_cache import device_list_cache
from webui.locate_coalescer import locate_coalescer

logger = logging.getLogger(__name__)

_locate_semaphore = asyncio.Semaphore(config.LOCATE_CONCURRENCY)

# asyncio.to_thread() would use the process-wide default executor, sized
# min(32, cpu_count + 4) - on a small container that's often 5-8 workers,
# shared with anything else in the process that happens to use the default
# executor. Every blocking call this app makes (device list, locate, sound,
# register - one poll tick per device too, see webui/scheduler.py) goes
# through here, and each one can now legitimately sit waiting on
# query_throttle for a few seconds if several devices' polls land close
# together (the common case: anything on the default schedule shares the
# same */5 * * * * tick) - a small shared pool meant a handful of those
# waits alone could exhaust every worker, leaving unrelated requests (a
# page load, a manual click) with no thread to run on at all. A dedicated,
# generously-sized pool here means a throttle wait only ever costs its own
# slot, not the whole app's ability to serve anything else.
_executor = ThreadPoolExecutor(max_workers=32, thread_name_prefix="gfmt-blocking")

# The actual rate limiter lives in NovaApi/query_throttle.py now - it's the
# same instance NovaApi/nova_request.py and SpotApi/spot_request.py wait on
# directly, so every call to Google's backend is gated exactly once,
# whether it came from here or from the CLI. `query_gate` stays as a name
# so webui/routers/auth.py and webui/routers/metrics.py (which read
# `query_gate.waiting`) don't need to change. Point it at config.yaml
# (editable on the Config page) instead of the env-var defaults that apply
# when running standalone via the CLI.
query_gate = query_throttle
query_throttle.configure(settings=settings_store.load)


async def run_blocking(func, *args, **kwargs):
    # No explicit throttle wait here anymore - nova_request()/spot_request()
    # (the two actual HTTP call points, wherever func eventually reaches
    # them) already wait their turn on the same query_throttle instance.
    # Dispatched onto _executor rather than asyncio.to_thread()'s default
    # pool - see _executor's own comment above.
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(_executor, lambda: func(*args, **kwargs))


def fetch_device_details() -> list[dict]:
    """The account's device list as get_device_details() dicts, through the
    shared day-long cache (see webui/device_list_cache.py)."""
    def _fetch():
        return get_device_details(parse_device_list_protobuf(request_device_list()))
    return device_list_cache.get_or_fetch(_fetch) + apple_findmy.extra_device_details()


async def _with_apple_report(canonic_id: str, name: str, locations: list[dict]) -> list[dict]:
    """Adds the newest Apple Find My report for a tag that also has an Apple
    key (see webui/apple_findmy.py) - an Apple hiccup never costs the
    Google result."""
    try:
        report = await apple_findmy.fetch_location(canonic_id)
    except Exception as e:  # noqa: BLE001
        logger.warning("Apple Find My fetch failed for %s: %s", name, e)
        return locations
    if report is None:
        return locations
    return sorted([*locations, report], key=lambda loc: loc.get("time") or 0, reverse=True)


def _android_id_for(canonic_id: str) -> int | None:
    for detail in fetch_device_details():
        if detail["canonic_id"] == canonic_id:
            return detail.get("android_id") if detail.get("is_phone") else None
    return None


def with_phone_status(locations: list[dict], status: dict | None) -> list[dict]:
    """Folds a phone's own answer (NovaApi/ExecuteAction/LocatePhone) into a
    locate result: its fix goes first as the newest, own report, and every
    location carries the battery/Wi-Fi/SIM values so the Devices page and
    the forwarders see them next to whichever fix they use."""
    if not status:
        return locations
    extra = {
        "battery_pct": status.get("battery_pct"),
        "wifi_ssid": status.get("wifi_ssid"),
        "sim_name": status.get("sim_name"),
    }
    merged = [{**loc, **extra} for loc in locations]
    fix = status.get("location")
    if fix and fix.get("time"):
        from NovaApi.ExecuteAction.LocateTracker.decrypt_locations import create_map_links
        merged.insert(0, {
            "latitude": fix["latitude"], "longitude": fix["longitude"], "altitude": None,
            "time": fix["time"], "is_semantic": False, "semantic_name": None,
            # Not one of Common.proto's Status values: the phone answered
            # this itself rather than Google relaying a stored report.
            "status": "PHONE", "status_id": None,
            "accuracy": fix["accuracy"], "is_own_report": True,
            "map_links": create_map_links(fix["latitude"], fix["longitude"]),
            **extra,
        })
    return merged


def _locate_with_phone_status(canonic_id: str, name: str, timeout: float, phone_status: bool) -> list[dict]:
    if canonic_id.startswith(PHONE_ID_PREFIX):
        # No canonic id to run a tracker locate with - the phone's own
        # answer is all there is.
        android_id = _android_id_for(canonic_id)
        if not android_id:
            raise ValueError(f"{name} is no longer in the account's device list")
        return with_phone_status([], get_phone_status(android_id, name, timeout))
    locations = get_location_data_for_device(canonic_id, name, timeout)
    if not phone_status:
        return locations
    try:
        android_id = _android_id_for(canonic_id)
    except Exception:  # noqa: BLE001 - a device-list hiccup must never cost the locate itself
        logger.warning("Couldn't look up %s in the device list for a phone status request", name, exc_info=True)
        return locations
    if not android_id:
        return locations
    return with_phone_status(locations, get_phone_status(android_id, name, timeout))


async def locate_device(canonic_id: str, name: str, timeout: float = config.LOCATE_TIMEOUT_S,
                        phone_status: bool = False):
    """phone_status: also ask an Android phone itself for its battery,
    Wi-Fi, SIM and own fix (an "advanced" request - it pings the phone).
    No effect on trackers."""
    if demo_mode.is_demo_mode():
        return demo_data.fake_locate_result(canonic_id)

    # Coalesced per canonic_id (see webui/locate_coalescer.py) - if a locate
    # for this device is already in flight (e.g. a cron poll tick and a
    # manual click landing at the same moment), this call joins it instead
    # of starting a second Nova+FCM round trip. The semaphore is acquired
    # inside the coalesced fetch, so it's only held once per actual fetch,
    # not once per caller.
    async def _fetch():
        if canonic_id.startswith(apple_findmy.APPLE_ID_PREFIX):
            # Only on Apple's network - nothing to ask Google.
            locations = await _with_apple_report(canonic_id, name, [])
            device_stats.record_result(canonic_id, locations)
            return locations
        async with _locate_semaphore:
            try:
                locations = await run_blocking(_locate_with_phone_status, canonic_id, name, timeout, phone_status)
            except Exception as e:
                crypto_status.record_failure(canonic_id, name, e)
                device_stats.record_failure(canonic_id)
                raise
        # Crypto status is about the Google reports only, so judged before
        # any Apple report joins them.
        google_found = bool(locations)
        locations = await _with_apple_report(canonic_id, name, locations)
        device_stats.record_result(canonic_id, locations)
        # An empty result (no reports, or a timeout) says nothing about the
        # keys either way.
        if google_found:
            crypto_status.record_ok(canonic_id, name)
        return locations

    # A plain locate must never join an advanced one's result (or the other
    # way round), so they coalesce separately.
    return await locate_coalescer.get_or_fetch(f"{canonic_id}|phone" if phone_status else canonic_id, _fetch)


async def locate_device_with_capture(canonic_id: str, name: str, timeout: float = config.LOCATE_TIMEOUT_S,
                                     capture: dict | None = None):
    """Same underlying request as locate_device(), plus the raw hex/protobuf-
    text behind the result (see get_location_data_for_device's `capture`
    param) - for the debug export (webui/routers/debug_export.py), which
    needs the wire payload itself, not just the decrypted locations.

    Pass a dict as `capture` to receive the raw data even when decrypting the
    response then fails (the payload is captured before that step), e.g. so
    webui/eid_upload.py can calibrate a tracker whose reports don't decrypt
    yet.

    Deliberately bypasses locate_coalescer: a caller joining someone else's
    in-flight fetch would get back an empty capture dict, since only the
    leader's call actually receives the FCM response. The debug export wants
    its own guaranteed real fetch instead, so it goes straight through the
    semaphore (same concurrency ceiling as every other locate path) without
    coalescing.

    Returns (locations, capture).
    """
    if demo_mode.is_demo_mode():
        # Defense-in-depth only - the one real caller, webui/routers/
        # debug_export.py, is blocked outright before this would ever run
        # in demo mode (a live-query export is disabled entirely, not
        # faked - see that router).
        return demo_data.fake_locate_with_capture_result(canonic_id)
    capture = {} if capture is None else capture
    async with _locate_semaphore:
        locations = await run_blocking(get_location_data_for_device, canonic_id, name, timeout, capture)
    return locations, capture


async def set_sound(canonic_id: str, should_start: bool, name: str | None = None, component: int = 0):
    if demo_mode.is_demo_mode():
        return demo_data.fake_sound_result(should_start)
    if canonic_id.startswith(PHONE_ID_PREFIX):
        android_id = await run_blocking(_android_id_for, canonic_id)
        if not android_id:
            raise ValueError("This phone is no longer in the account's device list")
        return await run_blocking(ring_phone, android_id, should_start, name)
    return await run_blocking(play_sound, canonic_id, should_start, name, component)


async def register_tracker(
    display_name: str = "GoogleFindMyTools µC",
    device_type: str = "DEVICE_TYPE_BEACON",
    manufacturer_name: str = "GoogleFindMyTools",
    model_name: str = "µC",
    image_url: str = "https://docs.espressif.com/projects/esp-idf/en/v4.3/esp32/_images/esp32-DevKitM-1-isometric.png",
    experimental_official_app_compat: bool = False,
):
    if demo_mode.is_demo_mode():
        return demo_data.fake_register_result(
            display_name=display_name, device_type=device_type, manufacturer_name=manufacturer_name,
            model_name=model_name, image_url=image_url,
            experimental_official_app_compat=experimental_official_app_compat,
        )
    result = await run_blocking(
        register_esp32, display_name=display_name, device_type=device_type,
        manufacturer_name=manufacturer_name, model_name=model_name, image_url=image_url,
        experimental_official_app_compat=experimental_official_app_compat,
    )
    # register_esp32() raises on failure rather than returning a sentinel,
    # so getting here already means success - invalidate the device-list
    # cache (see webui/device_list_cache.py) so the newly-registered
    # tracker shows up on the very next /devices/table load instead of
    # waiting out its TTL.
    device_list_cache.invalidate()
    return result
