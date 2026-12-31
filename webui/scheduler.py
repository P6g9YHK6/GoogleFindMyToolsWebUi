import asyncio
import functools
import hashlib
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from croniter import croniter

from webui import demo_mode, device_location_store, lost_mode, settings_store, staleness, ws
from webui.auth_state import is_logged_in
from webui.deps import locate_device
from webui.device_list_cache import device_list_cache
from webui.forwarders import config_store, latest_values_store, log_store, semantic_map

# These six are underscore-prefixed but deliberately shared with this module
# specifically - see policy.py's __all__ comment.
from webui.forwarders.policy import (
    _dispatch_forward,
    _endpoint_target,
    _format_response_for_log,
    _forward_one,
    _record_forward_result,
    _serialize_location,
)

logger = logging.getLogger("webui.scheduler")

_tasks: dict[str, asyncio.Task] = {}

# Of its own, so slow destinations can't take the threads everything else needs
_forward_pool = ThreadPoolExecutor(max_workers=32, thread_name_prefix="forward")
# Readings remembered per endpoint, far more than one Google response holds
_HANDLED_MAX = 60

_LOCATE_RETRY_ATTEMPTS = 3
_LOCATE_RETRY_DELAY_SECONDS = 2.0
_LOCATE_ALERT_THRESHOLD = 3

_consecutive_locate_failures: dict[str, int] = {}
_last_locate_failure_reason: dict[str, str] = {}


def wants_phone_status(endpoint_cfg: dict) -> bool:
    """An endpoint's "Request: Advanced" choice - see
    settings/_endpoint_fields.html."""
    return endpoint_cfg.get("locate_mode") == "advanced"


async def _locate_with_retries(canonic_id: str, name: str, phone_status: bool = False) -> list:
    for _ in range(_LOCATE_RETRY_ATTEMPTS - 1):
        try:
            return await locate_device(canonic_id, name, phone_status=phone_status)
        except Exception:
            await asyncio.sleep(_LOCATE_RETRY_DELAY_SECONDS)
    return await locate_device(canonic_id, name, phone_status=phone_status)


def _record_locate_failure(canonic_id: str, name: str, error: Exception) -> None:
    reason = str(error)
    if _last_locate_failure_reason.get(canonic_id) == reason:
        _consecutive_locate_failures[canonic_id] = _consecutive_locate_failures.get(canonic_id, 0) + 1
    else:
        _last_locate_failure_reason[canonic_id] = reason
        _consecutive_locate_failures[canonic_id] = 1

    count = _consecutive_locate_failures[canonic_id]
    if count >= _LOCATE_ALERT_THRESHOLD:
        logger.warning("Locate failed for %s: %s (%d in a row)", name, reason, count)
    else:
        logger.info("Locate failed for %s: %s (%d/%d before alerting)", name, reason, count, _LOCATE_ALERT_THRESHOLD)


def _clear_locate_failure(canonic_id: str) -> None:
    _consecutive_locate_failures.pop(canonic_id, None)
    _last_locate_failure_reason.pop(canonic_id, None)


def _merged_endpoint(canonic_id: str, endpoint_cfg: dict) -> tuple[str, dict]:
    """(url, endpoint config merged with its recorded runtime state) - see
    latest_values_store. Every forward needs this same merge before it can
    run the skip-gates or dispatch."""
    url = endpoint_cfg.get("url", "")
    return url, {**endpoint_cfg, **latest_values_store.get_endpoint_state(canonic_id, url)}

DEFAULT_CRON = "*/5 * * * *"

# Friendly names for the schedule editor's preset dropdown - the common cases
# most people actually want, so they never have to think about cron syntax
# at all. Anything else falls back to the "Custom" advanced builder below it
# (see webui/routers/settings.py's cron_presets/cron_preset_values, and
# webui/templates/settings/_endpoint_fields.html).
CRON_PRESETS = [
    ("Every minute", "* * * * *"),
    ("Every 5 minutes", "*/5 * * * *"),
    ("Every 15 minutes", "*/15 * * * *"),
    ("Every 30 minutes", "*/30 * * * *"),
    ("Every hour", "0 * * * *"),
    ("Every 2 hours", "0 */2 * * *"),
    ("Every 6 hours", "0 */6 * * *"),
    ("Once a day", "0 0 * * *"),
]


def _next_run(cron_expr: str, base: datetime) -> datetime | None:
    try:
        return croniter(cron_expr, base).get_next(datetime)
    except Exception as e:
        logger.warning("Invalid cron expression %r: %s", cron_expr, e)
        return None


def cron_preview(cron_expr: str, count: int = 3, base: datetime | None = None) -> dict:
    """Human-facing preview for the schedule editor: either the next `count`
    occurrences of cron_expr, pre-formatted (same convention as
    webui/routers/devices.py's other timestamp strings), or a validity
    flag - used both for the initial page render (as a Jinja global, see
    webui/templating.py) and by the live htmx preview in
    webui/routers/settings.py, so there's exactly one place that decides
    what "next run" means, and it can never disagree with the real poll
    loop above (which uses the same croniter call)."""
    cron_expr = (cron_expr or "").strip()
    if not cron_expr or not croniter.is_valid(cron_expr):
        return {"valid": False}
    it = croniter(cron_expr, base or datetime.now())
    runs = [it.get_next(datetime) for _ in range(count)]
    return {"valid": True, "runs_str": [r.strftime("%Y-%m-%d %H:%M") for r in runs]}


async def _alert_if_lost_device_found(canonic_id: str, name: str, new_locations: list[dict]) -> None:
    # Only the device list already cached (page loads and settings syncs
    # keep it fresh, and a lost mode change through the Manage section
    # refreshes it) - a poll never fetches it just for this.
    details = device_list_cache.peek()
    if not new_locations or not details:
        return
    is_lost = any(d["canonic_id"] == canonic_id and d.get("lost_mode") for d in details)
    lost_mode.alert_if_found(name, is_lost, new_locations)


def _wait_s(wake_at: datetime) -> float:
    """Seconds until the wall clock reads wake_at. The plain difference is an
    hour off across a clock change, the real one is the shorter of the two
    (see _wait_until for the case where that's too early)."""
    waits = [(wake_at - datetime.now()).total_seconds(), wake_at.timestamp() - time.time()]
    return min((w for w in waits if w > 0), default=0.0)


async def _wait_until(wake_at: datetime) -> None:
    while True:
        delay = _wait_s(wake_at)
        started = time.monotonic()
        await asyncio.sleep(delay)
        slept = time.monotonic() - started
        if slept < delay * 0.9 or datetime.now() >= wake_at:
            return


def _oldest_first(locations: list[dict]) -> list[dict]:
    """The order to send in: what a destination keeps (a retained MQTT
    message, "last position") has to end on the newest reading."""
    return list(reversed(device_location_store.sort_newest_first(list(reversed(locations)))))


def _reading_key(endpoint_cfg: dict, location: dict) -> str:
    """One reading for one endpoint. The request is part of it because the
    recorded state is shared by endpoints with the same URL."""
    request = [endpoint_cfg.get(k) for k in ("method", "headers", "body", "mqtt_client_id")]
    raw = repr((device_location_store._location_key(location), request))
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def _already_handled(merged: dict, key: str, seen_before: bool) -> bool:
    """Whether this endpoint is done with a reading: sent, or skipped by one
    of its filters. Not the same as "the app has seen it", which is also true
    after a failed send, or when another endpoint's schedule got it first."""
    handled = merged.get("handled")
    if handled is None:
        # Nothing recorded yet. An endpoint already in use before this was
        # tracked would send its last reading a second time otherwise.
        return seen_before and "last_forward_time" in merged
    return key in handled


def _save_endpoint_state(canonic_id: str, url: str, merged: dict, handled: list[str] | None) -> None:
    state = {k: merged[k] for k in latest_values_store.STATE_KEYS if k in merged}
    if handled is not None:
        # Read again: a "Send now" or another endpoint with this URL may have
        # added its own meanwhile.
        current = latest_values_store.get_endpoint_state(canonic_id, url).get("handled") or []
        state["handled"] = [*(k for k in current if k not in handled), *handled][-_HANDLED_MAX:]
        merged["handled"] = state["handled"]
    latest_values_store.set_endpoint_state(canonic_id, url, state)


async def _in_forward_pool(fn, *args):
    return await asyncio.get_running_loop().run_in_executor(_forward_pool, functools.partial(fn, *args))


async def _forward_readings(
    canonic_id: str, endpoint_cfg: dict, readings: list[tuple[dict, bool, bool]], name: str, google_name: str,
    device_meta: dict | None,
) -> None:
    """Everything one poll has for one endpoint: (location, seen before by
    the app, newest of the batch), oldest first."""
    url, merged = _merged_endpoint(canonic_id, endpoint_cfg)
    handled = list(merged.get("handled") or [])
    outcomes: list[tuple[str, dict]] = []
    for location, seen_before, is_most_recent in readings:
        key = _reading_key(endpoint_cfg, location)
        response_out: dict = {}
        status = await _in_forward_pool(
            _forward_one, merged, location, google_name, name, canonic_id, device_meta,
            _already_handled(merged, key, seen_before), is_most_recent, response_out,
        )
        outcomes.append((status, location))
        if not status.startswith("error") and key not in handled:
            handled.append(key)
        log_store.append(
            canonic_id=canonic_id,
            device_name=name,
            endpoint_type=endpoint_cfg.get("transport", "http"),
            target=_endpoint_target(endpoint_cfg),
            status=status,
            payload=_serialize_location(location),
            response=_format_response_for_log(response_out),
        )

    sent = [o for o in outcomes if o[0] == "ok"]
    failed = [o for o in outcomes if o[0].startswith("error")]
    now_ts = int(time.time())
    # Both when both happened: the position that did go out counts for the
    # distance filter, and the failure is what the status has to show.
    for status, location in [*sent[-1:], *failed[-1:]] or outcomes[-1:]:
        _record_forward_result(merged, status, location, name, now_ts)
    if not outcomes:
        _record_forward_result(merged, "no location", None, name, now_ts)
    _save_endpoint_state(canonic_id, url, merged, handled if outcomes else None)


async def _store_locations(canonic_id: str, name: str, locations: list[dict]) -> list[dict]:
    try:
        # In a thread: it rewrites the whole file, slow with many trackers
        return await asyncio.to_thread(
            device_location_store.set_last_location, canonic_id, locations, int(time.time()))
    except Exception as e:
        # A full or read-only disk is no reason not to forward
        logger.error("Couldn't save the location of %s: %s", name, e)
        return [{**loc, "_new_this_fetch": True} for loc in locations]


async def _poll_device(canonic_id: str):
    while True:
        device_cfg = config_store.get_device_config(canonic_id)
        if device_cfg is None:
            return
        endpoints = device_cfg.get("endpoints")
        if not endpoints:
            return

        now = datetime.now()
        next_runs = [_next_run(ep.get("cron", DEFAULT_CRON), now) for ep in endpoints]
        valid_next_runs = [t for t in next_runs if t is not None]
        if not valid_next_runs:
            logger.warning("No valid cron schedules for %s; stopping poll loop", canonic_id)
            return

        wake_at = min(valid_next_runs)
        await _wait_until(wake_at)
        due = [endpoints[i] for i, t in enumerate(next_runs) if t is not None and t <= wake_at]
        try:
            await _poll_once(canonic_id, device_cfg, due)
        except Exception:
            logger.exception("Polling %s failed, next try at its next run",
                             device_cfg.get("display_name") or device_cfg.get("google_name") or canonic_id)


async def _poll_once(canonic_id: str, device_cfg: dict, due: list[dict]) -> None:
    # name: local alias (settings.py's rows() syncs it; stored blank when
    # unset), falling back to google_name, then canonic_id. google_name:
    # the account's real, fixed name, synced the same way, falls back to
    # name. {{device_name}}/{{device_alias}} resolve to google_name/name
    # respectively - custom.py's build_context.
    name = device_cfg.get("display_name") or device_cfg.get("google_name") or canonic_id
    google_name = device_cfg.get("google_name") or name
    # Manufacturer/model/type/etc, synced by the same settings.py rows()
    # - this poll loop never talks to Google's device-list API itself.
    device_meta = device_cfg.get("device_meta")

    if not is_logged_in():
        # Don't trigger the Google login flow from the background poller.
        locations = []
    else:
        try:
            # One locate serves every endpoint due now, so it's an
            # advanced one if any of them asks for it.
            phone_status = any(wants_phone_status(ep) for ep in due)
            locations = await _locate_with_retries(canonic_id, name, phone_status)
        except Exception as e:
            locations = []
            _record_locate_failure(canonic_id, name, e)
        else:
            _clear_locate_failure(canonic_id)

    # Maps any SEMANTIC reading with a configured name to fixed
    # coordinates, once here, so storage and forwarding both see the
    # same result without either knowing about the mapping itself.
    locations = semantic_map.apply_semantic_mapping(locations, settings_store.load().get("semantic_location_map", {}))

    readings: list[tuple[dict, bool, bool]] = []
    if locations:
        # The stamped list set_last_location returns. Its transient
        # "_new_this_fetch" tells a genuinely new reading apart from
        # Google re-serving an old one - popped off right away so it
        # never leaks into the broadcast/forward payload.
        locations = await _store_locations(canonic_id, name, locations)
        seen_before = [not loc.pop("_new_this_fetch") for loc in locations]
        await _alert_if_lost_device_found(
            canonic_id, name, [loc for loc, seen in zip(locations, seen_before) if not seen],
        )
        # Google can bundle several readings per response, in no
        # particular order - for policy._skip_not_most_recent's toggle.
        newest: int | None = max((loc["time"] for loc in locations if loc.get("time") is not None), default=None)
        seen_by_id = {id(loc): seen for loc, seen in zip(locations, seen_before)}
        readings = [
            (loc, seen_by_id[id(loc)], newest is None or loc.get("time") == newest)
            for loc in _oldest_first(locations)
        ]

    # Side by side, so a destination that hangs only holds up itself
    await asyncio.gather(*(
        _forward_readings(canonic_id, endpoint, readings, name, google_name, device_meta) for endpoint in due
    ))

    # Display-only - forwarding above already saw the full
    # `locations`; this is just what's broadcast to the Devices
    # page's live map pins. Newest first - see
    # device_location_store.sort_newest_first's own docstring.
    display_locations = locations
    if display_locations:
        display_locations = device_location_store.sort_newest_first(display_locations)
    await ws.manager.broadcast({
        "type": "locate_result",
        "canonic_id": canonic_id,
        # google_name/raw display_name here, not the locally-scoped
        # name/alias above (name falls back to canonic_id, which
        # would otherwise show up as its own redundant "alias") -
        # matches webui/routers/devices.py's page-load "name"/"alias"
        # so the map popup (static/app.js's popupLabel) reads the
        # same regardless of which path reported the ping.
        "name": google_name,
        "alias": device_cfg.get("display_name"),
        "locations": display_locations,
        "source": "poll",
    })

    # A device with endpoints is covered here, on every poll tick,
    # instead of by webui/staleness.py's own separate sweep - see that
    # module's docstring. No-ops immediately for a device with alerting
    # not enabled/muted, so this is cheap to call unconditionally.
    staleness.check_device(canonic_id, device_cfg)


async def forward_now(canonic_id: str, index: int) -> dict | None:
    """Immediately forwards one endpoint's current location - the "send now"
    button in the settings UI. Bypasses both its cron schedule and its
    distance-skip threshold (via _dispatch_forward, not _forward_one) since
    forcing a send is the whole point. Returns the endpoint's config merged
    with its freshly-recorded state (see latest_values_store) - the same
    shape _endpoint_fields.html expects to render - or None if the
    device/endpoint no longer exists."""
    device_cfg = config_store.get_device_config(canonic_id)
    endpoints = device_cfg.get("endpoints", []) if device_cfg else []
    if not device_cfg or not (0 <= index < len(endpoints)):
        return None

    # See the matching comment in _poll_device above - name is the local
    # alias, google_name the account's real (fixed) name.
    name = device_cfg.get("display_name") or device_cfg.get("google_name") or canonic_id
    google_name = device_cfg.get("google_name") or name
    device_meta = device_cfg.get("device_meta")
    endpoint_cfg = endpoints[index]
    url, merged = _merged_endpoint(canonic_id, endpoint_cfg)

    try:
        locations = await locate_device(canonic_id, name, phone_status=wants_phone_status(endpoint_cfg))
    except Exception as e:
        locations = []
        logger.warning("Locate failed for %s: %s", name, e)

    # See the matching comment in _poll_device above.
    locations = semantic_map.apply_semantic_mapping(locations, settings_store.load().get("semantic_location_map", {}))

    handled = []
    status = "no location"
    for location in _oldest_first(locations):
        response_out: dict = {}
        status = await _in_forward_pool(
            _dispatch_forward, endpoint_cfg, location, google_name, name, canonic_id, device_meta, response_out,
        )
        if status == "ok":
            handled.append(_reading_key(endpoint_cfg, location))
        log_store.append(
            canonic_id=canonic_id,
            device_name=name,
            endpoint_type=endpoint_cfg.get("transport", "http"),
            target=_endpoint_target(endpoint_cfg),
            status=status,
            payload=_serialize_location(location),
            response=_format_response_for_log(response_out),
        )
        _record_forward_result(merged, status, location, name)

    if not locations:
        # Nothing to record per-location above - still needs its
        # last_forward_status/time updated to reflect this attempt.
        _record_forward_result(merged, status, None, name)

    _save_endpoint_state(canonic_id, url, merged, handled or None)
    return merged


def restart_device(canonic_id: str):
    existing = _tasks.pop(canonic_id, None)
    if existing:
        existing.cancel()

    if demo_mode.is_demo_mode():
        # A demo visitor saving a device must not spawn a real background
        # polling task - main.py's lifespan skips start_all() for the same reason.
        return

    device_cfg = config_store.get_device_config(canonic_id)
    if device_cfg and device_cfg.get("endpoints"):
        _tasks[canonic_id] = asyncio.create_task(_poll_device(canonic_id))


def start_all():
    for canonic_id in config_store.all_devices():
        restart_device(canonic_id)


def stop_all():
    for task in _tasks.values():
        task.cancel()
    _tasks.clear()


def dead_tasks() -> list[str]:
    """canonic_ids whose polling task crashed - ended via an unhandled
    exception rather than a normal return (a device with no endpoints, or
    every endpoint's cron invalid, exits _poll_device on purpose and isn't
    a failure) or a cancel from stop_all()/restart_device(). A crashed task
    never restarts itself - only a fresh start_all() (a container restart)
    respawns it. See webui/main.py's /health."""
    return [
        canonic_id for canonic_id, task in _tasks.items()
        if task.done() and not task.cancelled() and task.exception() is not None
    ]
