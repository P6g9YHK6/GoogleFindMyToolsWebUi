import json
import logging
from datetime import datetime

from fastapi import APIRouter, Request

from NovaApi.ListDevices.nbe_list_devices import request_device_list
from ProtoDecoders.decoder import get_device_details, parse_device_list_protobuf
from webui import (
    apple_findmy,
    crypto_status,
    demo_data,
    demo_mode,
    device_location_store,
    device_stats,
    lost_mode,
    scheduler,
    staleness,
)
from webui.auth_state import is_logged_in
from webui.deps import run_blocking
from webui.device_list_cache import device_list_cache
from webui.forwarders import config_store, latest_values_store
from webui.templating import templates

logger = logging.getLogger(__name__)

router = APIRouter()

# (emoji, plain label) per ProtoDecoders.DeviceUpdate_pb2.SpotDeviceType name
# (Spot/BLE tags only - phones don't carry this, see device_type_plain_label
# below). Kept here rather than in the decoder, which stays presentation-
# agnostic and just hands back the raw enum name. The plain label (no
# emoji) is also what {{type}} resolves to for forwarding templates (see
# webui/forwarders/custom.py) - an emoji has no business in a URL/header
# sent to a third-party service, so it's split out rather than stripped
# back out of the UI string at forward time.
_DEVICE_TYPE_LABELS = {
    "DEVICE_TYPE_BEACON": ("📡", "Beacon"),
    "DEVICE_TYPE_HEADPHONES": ("🎧", "Headphones"),
    "DEVICE_TYPE_KEYS": ("🔑", "Keys"),
    "DEVICE_TYPE_WATCH": ("⌚", "Watch"),
    "DEVICE_TYPE_WALLET": ("👛", "Wallet"),
    "DEVICE_TYPE_BAG": ("🎒", "Bag"),
    "DEVICE_TYPE_LAPTOP": ("💻", "Laptop"),
    "DEVICE_TYPE_CAR": ("🚗", "Car"),
    "DEVICE_TYPE_REMOTE_CONTROL": ("🎮", "Remote control"),
    "DEVICE_TYPE_BADGE": ("🪪", "Badge"),
    "DEVICE_TYPE_BIKE": ("🚲", "Bike"),
    "DEVICE_TYPE_CAMERA": ("📷", "Camera"),
    "DEVICE_TYPE_CAT": ("🐱", "Cat"),
    "DEVICE_TYPE_CHARGER": ("🔌", "Charger"),
    "DEVICE_TYPE_CLOTHING": ("👕", "Clothing"),
    "DEVICE_TYPE_DOG": ("🐶", "Dog"),
    "DEVICE_TYPE_NOTEBOOK": ("📓", "Notebook"),
    "DEVICE_TYPE_PASSPORT": ("🛂", "Passport"),
    "DEVICE_TYPE_PHONE": ("📱", "Phone"),
    "DEVICE_TYPE_SPEAKER": ("🔊", "Speaker"),
    "DEVICE_TYPE_TABLET": ("📱", "Tablet"),
    "DEVICE_TYPE_TOY": ("🧸", "Toy"),
    "DEVICE_TYPE_UMBRELLA": ("☂️", "Umbrella"),
    "DEVICE_TYPE_STYLUS": ("🖊️", "Stylus"),
    "DEVICE_TYPE_EARBUDS": ("🎧", "Earbuds"),
    "DEVICE_TYPE_LUGGAGE": ("🧳", "Luggage"),
}


def device_type_plain_label(device_type: str | None, is_phone: bool) -> str | None:
    """Just "Beacon"/"Phone"/etc, no emoji - what {{type}} resolves to for
    forwarding templates (see webui/forwarders/custom.py) and what
    _device_type_label below decorates for the UI."""
    if is_phone:
        return "Phone"
    if not device_type:
        return None
    if device_type in _DEVICE_TYPE_LABELS:
        return _DEVICE_TYPE_LABELS[device_type][1]
    # Unmapped (DEVICE_TYPE_UNKNOWN, or a type added to Google's schema
    # after this list was last updated) - a readable fallback beats a
    # crash or a blank cell/value.
    return device_type.removeprefix("DEVICE_TYPE_").replace("_", " ").title()


def _device_type_label(device_type: str | None, is_phone: bool) -> str | None:
    """UI-only decoration of device_type_plain_label above, with an emoji
    up front - see devices/_table.html's "Device" column."""
    plain = device_type_plain_label(device_type, is_phone)
    if plain is None:
        return None
    if is_phone:
        return f"📱 {plain}"
    # device_type is guaranteed non-None here (device_type_plain_label above
    # already returned non-None with is_phone False, which only happens when
    # device_type itself was truthy) - the "or ''" is just to satisfy .get()'s
    # str-only key type.
    emoji = _DEVICE_TYPE_LABELS.get(device_type or "", ("🏷️", ""))[0]
    return f"{emoji} {plain}"


def _last_seen_from_persisted_locations(last: dict | None) -> int | None:
    """Fallback last-seen source for devices with no hardwareInfo.lastSeenTime
    (see ProtoDecoders/decoder.py:get_last_seen) - Spot/BLE tags don't carry
    that, and Google's own device-list response doesn't otherwise expose a
    tag's last-seen time until it's actively been located at least once
    (confirmed against a live account: the real web app only shows it after
    a manual locate, sourced from its own real-time push channel - a
    different, much more complex API this project doesn't implement). Using
    the most recent location we've actually fetched (manual click or cron)
    gets the same practical result without needing that.
    """
    if not last:
        return None
    times = [loc["time"] for loc in last["locations"] if not loc.get("is_semantic") and loc.get("time")]
    return max(times) if times else None


def _next_poll(canonic_id: str) -> datetime | None:
    """Soonest upcoming poll across this device's configured endpoints, for
    the Devices page - reuses scheduler._next_run directly (the same
    function the real poll loop waits on, see webui/scheduler.py's
    _poll_device) so this can never disagree with when a poll actually
    fires. None if the device has no endpoints configured, or none of them
    have a valid cron."""
    device_cfg = config_store.get_device_config(canonic_id)
    endpoints = device_cfg.get("endpoints") if device_cfg else None
    if not endpoints:
        return None
    now = datetime.now()
    next_runs = [scheduler._next_run(ep.get("cron", scheduler.DEFAULT_CRON), now) for ep in endpoints]
    valid_next_runs = [t for t in next_runs if t is not None]
    if not valid_next_runs:
        return None
    return min(valid_next_runs)


async def get_devices() -> list[dict]:
    # Two independent triggers (see webui/demo_mode.py): DEMO_MODE=1 itself,
    # or - the narrower case - a normal instance with no account signed in
    # yet, shown as an onboarding placeholder. Short-circuits before any
    # Nova/store call, not just before rendering, so neither ever reaches
    # the real device-list fetch below.
    if demo_mode.is_demo_mode() or demo_mode.devices_placeholder_active():
        device_details = demo_data.demo_device_details()
    else:
        def _fetch():
            result_hex = request_device_list()
            return get_device_details(parse_device_list_protobuf(result_hex))

        device_details = await run_blocking(device_list_cache.get_or_fetch, _fetch)
    if demo_mode.is_demo_mode() or demo_mode.devices_placeholder_active():
        apple_keys = {}
    else:
        # Tags only on Apple's network (webui/apple_findmy.py) aren't in
        # Google's list.
        device_details = [*device_details, *apple_findmy.extra_device_details()]
        apple_keys = apple_findmy.all_keys()

    devices = []
    for detail in device_details:
        canonic_id = detail["canonic_id"]
        last = device_location_store.get_last_location(canonic_id)
        # _last_seen_from_persisted_locations must stay correct regardless
        # of the display preference below, so it reads last["locations"]
        # unfiltered - only what's actually shown ("last_locations") is
        # narrowed down.
        last_seen = detail["last_seen"] or _last_seen_from_persisted_locations(last)
        next_poll = _next_poll(canonic_id)
        # The local nickname (if any - see webui/routers/settings.py) and how
        # many forwarding endpoints are configured, straight off the same
        # forwarding config _next_poll above already reads per device.
        device_cfg = config_store.get_device_config(canonic_id)
        # Newest first - Google can bundle several readings in one response,
        # not necessarily in chronological order (see
        # device_location_store.sort_newest_first's own docstring).
        last_locations = last["locations"] if last else None
        if last_locations:
            last_locations = device_location_store.sort_newest_first(last_locations)
        # Sharing/ownership info (see ProtoDecoders.decoder.get_device_details)
        # - "Owner only" for the common case (just your own account, isOwner
        # true) rather than listing yourself back to yourself.
        shared_with = [a["email"] for a in detail["access"] if not a["this_account"]]
        # The phone's own battery/Wi-Fi/SIM answer, carried on every
        # location of its last locate (see webui/deps.py's with_phone_status).
        phone_status = None
        for loc in last_locations or []:
            if any(loc.get(k) is not None for k in ("battery_pct", "wifi_ssid", "sim_name")):
                phone_status = {k: loc.get(k) for k in ("battery_pct", "wifi_ssid", "sim_name")}
                break
        # Quiet freshness chip (webui/staleness.py's display_status) - not
        # this device's opt-in alerting status (most devices never configure
        # that, see default_staleness), just "how old is the newest ping".
        staleness_cfg = latest_values_store.get_device_staleness(canonic_id)
        # The opt-in alerting config/status, shown in the card's own Alerts
        # disclosure - a different, gated signal from staleness_display
        # above (see staleness.compute_status's own docstring).
        alerts_cfg = {**staleness.default_staleness(), **staleness_cfg}
        alerts_status = staleness.compute_status(canonic_id, alerts_cfg)
        devices.append({
            "name": detail["name"],
            # No name in Google's list: `name` is made up from the model or
            # type (ProtoDecoders/decoder.py:fallback_name).
            "name_is_fallback": bool(detail.get("name_is_fallback")),
            "canonic_id": canonic_id,
            "staleness_display": staleness.display_status(canonic_id, staleness_cfg),
            "alerts_cfg": alerts_cfg,
            "alerts_status": alerts_status,
            "alerts_last_fix_str": (
                datetime.fromtimestamp(alerts_status["last_fix_time"]).strftime("%Y-%m-%d %H:%M:%S")
                if alerts_status["last_fix_time"] else None
            ),
            # Lets webui/tracked_registrations.py's matching exclude phones
            # up front - a registered tracker's identity should never
            # legitimately collide with one, but there's no reason to risk
            # it (see that module's docstring).
            "is_phone": detail["is_phone"],
            "is_fast_pair": bool(detail.get("is_fast_pair")),
            "alias": device_cfg.get("display_name") if device_cfg else None,
            "endpoint_count": len(device_cfg.get("endpoints") or []) if device_cfg else 0,
            "last_locations": last_locations,
            "last_fetched_at_str": (
                datetime.fromtimestamp(last["fetched_at"]).strftime("%Y-%m-%d %H:%M:%S") if last else None
            ),
            "last_seen_str": datetime.fromtimestamp(last_seen).strftime("%Y-%m-%d %H:%M:%S") if last_seen else None,
            # Raw epoch seconds for the table view's sort keys (see
            # devices/_rows.html's data-sort-value).
            "last_seen_ts": last_seen,
            "last_fetched_at_ts": last["fetched_at"] if last else None,
            "next_poll_str": next_poll.strftime("%Y-%m-%d %H:%M:%S") if next_poll else None,
            # Raw epoch seconds alongside the formatted string above, for the
            # live countdown static/app.js ticks down client-side (see
            # devices/_table.html's data-next-poll-ts) - a formatted string
            # alone can't be recomputed against "now" every second.
            "next_poll_ts": int(next_poll.timestamp()) if next_poll else None,
            # Device metadata from Google's own response - see
            # ProtoDecoders.decoder.get_device_details and this module's
            # _device_type_label. image_url/manufacturer/model/carrier/
            # codename/imei/registered_at_str are None when Google doesn't
            # report them (e.g. no hardwareInfo for a Spot/BLE tag).
            "image_url": detail["image_url"],
            "type_label": _device_type_label(detail["device_type"], detail["is_phone"]),
            "type_id": detail["type_id"],
            "manufacturer": detail["manufacturer"],
            "model": detail["model"],
            "carrier": detail["carrier"],
            "codename": detail["codename"],
            "imei": detail["imei"],
            "registered_at_str": (
                datetime.fromtimestamp(detail["registered_at"]).strftime("%Y-%m-%d %H:%M:%S")
                if detail["registered_at"] else None
            ),
            "shared_with": shared_with,
            "phone_status": phone_status,
            "crypto": crypto_status.chip(canonic_id),
            # Which networks this tag is found on (Apple key: webui/apple_findmy.py).
            "networks": detail.get("networks") or (["google", "apple"] if canonic_id in apple_keys else ["google"]),
            "stats": device_stats.get(canonic_id),
            "lost_mode": bool(detail.get("lost_mode")),
            "lost_contact": lost_mode.device_contact_override(canonic_id) or {},
            "key_rotation_needed": bool(detail.get("key_rotation_needed")),
            "is_shared": bool(detail.get("is_shared")),
            "ringing_volume": detail.get("ringing_volume"),
            "ringing_volume_supported": bool(detail.get("ringing_volume_supported")),
            "components": detail.get("components") or [],
            # False only when Google lists the device's actions without a
            # complete sound pair (ProtoDecoders/decoder.py:can_play_sound).
            "can_sound": detail.get("can_sound"),
        })
    return devices


DEVICES_VIEW_COOKIE = "devices_view"


def _devices_view(request: Request) -> str:
    """Cards or table, as last picked with the switch in devices/list.html -
    a cookie (set client-side there) rather than localStorage, so every
    server render of the fragment, including the ones a Refresh or an Alerts
    save triggers, comes back in the same view. Anything unexpected falls
    back to cards."""
    return "table" if request.cookies.get(DEVICES_VIEW_COOKIE) == "table" else "cards"


@router.get("/")
async def index(request: Request):
    return templates.TemplateResponse(request, "devices/list.html", {"devices_view": _devices_view(request)})


def _map_devices_json(devices: list[dict]) -> str:
    """Feeds devices/_table.html's inline script, which seeds the map with
    each device's last known locations on page load (see static/app.js's
    seedMapMarkers) - trimmed to just what the map needs instead of reusing
    the full `devices` context (next-poll times, etc. would just be dead
    weight in the page's HTML)."""
    payload = [
        {
            "canonic_id": d["canonic_id"],
            "name": d["name"],
            "alias": d["alias"],
            "is_phone": d["is_phone"],
            "locations": d["last_locations"] or [],
        }
        for d in devices
    ]
    # Every "<", not just "</": a name with "<!--<script>" in it would keep the
    # page's own </script> from ending the block.
    return json.dumps(payload, default=str).replace("<", "\\u003c")


@router.get("/devices/table")
async def devices_table(request: Request):
    return await render_devices_table(request)


async def render_devices_table(request: Request, flash: dict | None = None):
    """The fragment itself, with an optional one-off notice on top (e.g. the
    outcome of a Manage action, see webui/routers/manage.py)."""
    # devices_placeholder_active() (see webui/demo_mode.py) deliberately does
    # NOT flow through is_logged_in() - it's the "no account yet" case, not
    # "logged in" - so it needs its own clause here rather than relying on
    # the is_logged_in() gate alone.
    if not is_logged_in() and not demo_mode.devices_placeholder_active():
        return templates.TemplateResponse(request, "_not_signed_in.html", {})
    try:
        devices = await get_devices()
    except Exception as e:
        # A bare 500 never gets swapped in, so the page would say "Loading"
        # forever with the reason only in the server's log.
        logger.warning("Couldn't load the device list: %s", e)
        return templates.TemplateResponse(request, "devices/_load_error.html", {
            "error": str(e) or type(e).__name__, "flash": flash,
        })
    return templates.TemplateResponse(
        request, "devices/_table.html", {
            "devices": devices,
            "map_devices_json": _map_devices_json(devices),
            "devices_view": _devices_view(request),
            "duration_presets": staleness.DURATION_PRESETS,
            "duration_preset_values": staleness.DURATION_PRESET_VALUES,
            "repeat_off": staleness.REPEAT_OFF,
            "stat_fields": device_stats.FIELDS,
            "flash": flash,
            "apple_pending": [] if demo_mode.is_demo_mode() else apple_findmy.pending_keys(),
            "lost_contact_default": lost_mode.default_contact(),
        }
    )


@router.post("/devices/refresh")
async def devices_refresh(request: Request):
    """The Devices page's "Refresh" button (see devices/list.html) - reads
    the account's device list through the shared device_list_cache slot
    (webui/device_list_cache.py, now kept for a full day, see
    config.DEVICE_LIST_CACHE_TTL_S), so a manual bypass has to invalidate
    that shared slot, not just re-run this page's own query. Re-renders the
    same table a plain page load would, now forced to actually hit Google
    instead of serving the cached list."""
    device_list_cache.invalidate()
    return await devices_table(request)


@router.post("/devices/{canonic_id}/stats/reset")
async def reset_device_stats(request: Request, canonic_id: str):
    if not is_logged_in() and not demo_mode.devices_placeholder_active():
        return templates.TemplateResponse(request, "_not_signed_in.html", {})
    device_stats.reset(canonic_id)
    return await devices_table(request)


@router.post("/devices/{canonic_id}/staleness")
async def update_device_staleness(request: Request, canonic_id: str):
    # Same gate as devices_table() above, but checked before the mutation
    # below rather than only at the final re-render - otherwise an
    # unauthenticated request could still write to latest_values_store even
    # though the response it gets back is the signed-out placeholder.
    if not is_logged_in() and not demo_mode.devices_placeholder_active():
        return templates.TemplateResponse(request, "_not_signed_in.html", {})

    form = await request.form()
    existing = {**staleness.default_staleness(), **latest_values_store.get_device_staleness(canonic_id)}

    new_enabled = form.get("enabled", "0") == "1"
    new_threshold = staleness.parse_duration_field(form, "threshold", allow_off=False)
    new_repeat = staleness.parse_duration_field(form, "repeat", allow_off=True)
    new_template = str(form.get("message_template", "") or "").strip() or staleness.DEFAULT_MESSAGE_TEMPLATE
    new_muted = form.get("muted", "0") == "1"

    staleness_cfg = dict(existing)
    staleness_cfg["enabled"] = new_enabled
    staleness_cfg["threshold_s"] = new_threshold
    staleness_cfg["repeat_s"] = new_repeat
    staleness_cfg["message_template"] = new_template
    staleness_cfg["muted"] = new_muted
    # Turning tracking off (or muting it) also clears any in-flight alert
    # streak, rather than leaving a stale "alert_active" flag that would
    # otherwise immediately fire a "back online" recovery notice the moment
    # it's turned back on again for a device that, in the meantime, never
    # actually recovered.
    if not new_enabled or new_muted:
        staleness_cfg["alert_active"] = False
        staleness_cfg["last_alert_sent_at"] = None

    latest_values_store.set_device_staleness(canonic_id, staleness_cfg)

    return await devices_table(request)
