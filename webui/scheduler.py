import asyncio
import logging
import time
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
        await asyncio.sleep(max(0.0, (wake_at - datetime.now()).total_seconds()))

        due_indices = [i for i, t in enumerate(next_runs) if t is not None and t <= wake_at]

        # name: local alias (settings.py's rows() syncs it), falls back to
        # canonic_id. google_name: the account's real, fixed name, synced
        # the same way, falls back to name. {{device_name}}/{{device_alias}}
        # resolve to google_name/name respectively - custom.py's build_context.
        name = device_cfg.get("display_name", canonic_id)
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
                phone_status = any(wants_phone_status(endpoints[i]) for i in due_indices)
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

        already_seen_by_index: list[bool] = []
        is_most_recent_by_index: list[bool] = []
        if locations:
            # Reassigned to the stamped list set_last_location returns, so
            # the Devices page's "last locate result" reflects cron polls
            # too. Its transient "_new_this_fetch" tells a genuinely new
            # reading apart from Google re-serving an old one - popped off
            # right away so it never leaks into the broadcast/forward payload.
            locations = device_location_store.set_last_location(canonic_id, locations, int(time.time()))
            already_seen_by_index = [not loc.pop("_new_this_fetch") for loc in locations]
            # Google can bundle several readings per response, in no
            # particular order - for policy._skip_not_most_recent's toggle.
            most_recent_time: int | None = max(
                (loc["time"] for loc in locations if loc.get("time") is not None), default=None,
            )
            is_most_recent_by_index = [
                most_recent_time is None or loc.get("time") == most_recent_time for loc in locations
            ]
            await _alert_if_lost_device_found(
                canonic_id, name,
                [loc for loc, seen in zip(locations, already_seen_by_index) if not seen],
            )

        # Keyed by endpoint index (last location in the batch wins), also
        # carrying which location + merged config/state each result used -
        # captured up front rather than re-reading `endpoints` after the
        # fact, since a concurrent settings save could change it mid-poll.
        results: dict[int, dict] = {}
        for location, already_seen, is_most_recent in zip(locations, already_seen_by_index, is_most_recent_by_index):
            for i in due_indices:
                url, merged = _merged_endpoint(canonic_id, endpoints[i])
                response_out: dict = {}
                status = await asyncio.to_thread(
                    _forward_one, merged, location, google_name, name, canonic_id, device_meta,
                    already_seen, is_most_recent, response_out,
                )
                results[i] = {"status": status, "location": location, "url": url, "merged": merged}
                log_store.append(
                    canonic_id=canonic_id,
                    device_name=name,
                    endpoint_type=endpoints[i].get("transport", "http"),
                    target=_endpoint_target(endpoints[i]),
                    status=status,
                    payload=_serialize_location(location),
                    response=_format_response_for_log(response_out),
                )
        for i in due_indices:
            if i not in results:
                url, merged = _merged_endpoint(canonic_id, endpoints[i])
                results[i] = {"status": "no location", "location": None, "url": url, "merged": merged}

        now_ts = int(time.time())
        for result in results.values():
            _record_forward_result(result["merged"], result["status"], result["location"], name, now_ts)
            state = {k: result["merged"][k] for k in latest_values_store.STATE_KEYS if k in result["merged"]}
            latest_values_store.set_endpoint_state(canonic_id, result["url"], state)

        if due_indices:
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
    name = device_cfg.get("display_name", canonic_id)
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

    status = "no location"
    for location in locations:
        endpoint_location = location
        response_out: dict = {}
        status = await asyncio.to_thread(
            _dispatch_forward, endpoint_cfg, endpoint_location, google_name, name, canonic_id, device_meta,
            response_out,
        )
        log_store.append(
            canonic_id=canonic_id,
            device_name=name,
            endpoint_type=endpoint_cfg.get("transport", "http"),
            target=_endpoint_target(endpoint_cfg),
            status=status,
            payload=_serialize_location(endpoint_location),
            response=_format_response_for_log(response_out),
        )
        _record_forward_result(merged, status, endpoint_location, name)

    if not locations:
        # Nothing to record per-location above - still needs its
        # last_forward_status/time updated to reflect this attempt.
        _record_forward_result(merged, status, None, name)

    state = {k: merged[k] for k in latest_values_store.STATE_KEYS if k in merged}
    latest_values_store.set_endpoint_state(canonic_id, url, state)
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
