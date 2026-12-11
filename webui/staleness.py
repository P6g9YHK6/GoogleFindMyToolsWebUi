"""Per-device staleness alerting (issue #22): "this device hasn't produced a
newer location fix in longer than expected", used as a proxy for a dead
battery or a BLE tag that's drifted out of range of any nearby phone.

Deliberately time-only, no movement/distance check and no new history of its
own - just a live comparison between now and the newest "time" already on
file for this device (see webui/device_location_store.py), the same signal
the Devices page itself shows. Config + the small bit of alert-dedup
bookkeeping needed to avoid re-notifying every sweep live in
webui/forwarders/latest_values_store.py (get_device_staleness/
set_device_staleness), not here and not in forwarding.yaml - see that
module's own comment for why.

Distinct concern from webui/scheduler.py (owns *when* a device gets polled)
and webui/forwarders/policy.py (owns *whether a fix is worth forwarding*) -
this owns neither; it just asks "is the newest fix we have too old". A
device with forwarding endpoints configured gets check_device() called
inline on every one of scheduler.py's own poll ticks instead of a separate
pass re-deriving the same thing from the fix that tick just persisted;
sweep_once()'s own timer only still covers devices with no endpoints at
all, since those are never polled by scheduler.py's per-device cron loop in
the first place.
"""

import asyncio
import logging
import re
import time

from webui import config, device_location_store, settings_store
from webui.forwarders import config_store, latest_values_store

logger = logging.getLogger("webui.staleness")

# Whether the general outage warning is currently raised. In memory only: a
# restart during an outage just sends the warning once more.
_general_outage_active = False

_TOKEN_RE = re.compile(r"\{\{(\w+)\}\}")

DEFAULT_MESSAGE_TEMPLATE = "No update from {{device_name}} in over {{threshold}}"


def render_template(template: str, ctx: dict) -> str:
    """Same {{name}} substitution convention as forwarding endpoints (see
    webui/forwarders/custom.py's own _render) - not shared code with that
    module since it's private there and this alert message template has a
    much smaller, fixed vocabulary (see _alert_context below), not
    per-endpoint custom variables. An unresolved token (a typo) is left in
    place rather than dropped, same reasoning as custom.py's own version:
    obvious in the actual notification instead of silently sending less
    than intended."""
    if not template:
        return ""
    return _TOKEN_RE.sub(lambda m: str(ctx.get(m.group(1), m.group(0))), template)

# Friendly duration choices for the threshold/repeat selects - same "preset
# dropdown + custom fallback" shape as webui/scheduler.py's CRON_PRESETS,
# just for a plain duration instead of a cron expression. Both the threshold
# and the repeat-cadence field reuse this same list (see the Staleness page
# template) - the user asked for one consistent control, not two different
# vocabularies.
DURATION_PRESETS: list[tuple[str, int]] = [
    ("6 hours", 6 * 3600),
    ("12 hours", 12 * 3600),
    ("24 hours", 24 * 3600),
    ("2 days", 2 * 24 * 3600),
    ("3 days", 3 * 24 * 3600),
    ("1 week", 7 * 24 * 3600),
]
DURATION_PRESET_VALUES = {value for _, value in DURATION_PRESETS}

# Sentinel posted by the repeat-cadence select's "Off" option (never a real
# duration value) - "alert once when it goes stale, then stay silent until
# it recovers" rather than nagging on every sweep.
REPEAT_OFF = "off"


def default_staleness() -> dict:
    return {
        "enabled": False,
        "threshold_s": None,
        "repeat_s": None,
        "message_template": DEFAULT_MESSAGE_TEMPLATE,
        "muted": False,
        "alert_active": False,
        "last_alert_sent_at": None,
    }


def parse_duration_field(form, base_name: str, allow_off: bool) -> int | None:
    """(preset select + "Custom" hours input) -> seconds, or None. allow_off
    additionally recognizes REPEAT_OFF ("alert once, don't repeat"), never
    offered on the threshold field itself."""
    preset = (form.get(f"{base_name}_preset", "") or "").strip()
    if allow_off and preset == REPEAT_OFF:
        return None
    if preset:
        try:
            return int(preset)
        except ValueError:
            pass
    custom_hours = (form.get(f"{base_name}_custom_hours", "") or "").strip()
    try:
        hours = float(custom_hours)
    except ValueError:
        return None
    return int(hours * 3600) if hours > 0 else None


def format_duration(seconds: float | int | None) -> str:
    """"2 days"/"18 hours"/"45 minutes" - coarse on purpose, this is for a
    notification message, a table cell, or a tooltip, not a precise log
    timestamp."""
    if seconds is None:
        return "?"
    seconds = int(seconds)
    if seconds < 3600:
        minutes = max(1, seconds // 60)
        return f"{minutes} minute{'s' if minutes != 1 else ''}"
    if seconds < 86400:
        hours = seconds // 3600
        return f"{hours} hour{'s' if hours != 1 else ''}"
    days = seconds // 86400
    return f"{days} day{'s' if days != 1 else ''}"


def _newest_fix_time(canonic_id: str) -> int | None:
    """The freshest "time" (the fix's own timestamp, not when we happened to
    fetch it - see device_location_store.py's first_seen for that other,
    deliberately-not-used-here signal) ever seen for this device, or None if
    nothing's ever been located. Ever seen, not just in the last fetch -
    see device_location_store.get_newest_fix_time for why."""
    return device_location_store.get_newest_fix_time(canonic_id)


def compute_status(canonic_id: str, staleness_cfg: dict, now: float | None = None) -> dict:
    """Pure function: this device's current staleness status, given its
    config (see latest_values_store.get_device_staleness) - used by both the
    sweep below and the Staleness page's own render, so the two can never
    disagree about what "stale" means."""
    now = time.time() if now is None else now
    enabled = bool(staleness_cfg.get("enabled"))
    muted = bool(staleness_cfg.get("muted"))
    threshold_s = staleness_cfg.get("threshold_s")
    last_fix_time = _newest_fix_time(canonic_id)
    has_data = last_fix_time is not None
    age_s = (now - last_fix_time) if last_fix_time is not None else None
    is_stale = bool(enabled and threshold_s and age_s is not None and age_s > threshold_s)
    return {
        "enabled": enabled,
        "muted": muted,
        "threshold_s": threshold_s,
        "last_fix_time": last_fix_time,
        "age_s": age_s,
        "has_data": has_data,
        "is_stale": is_stale,
    }


# Display-only freshness threshold for the Devices page's Fresh/Stale chip -
# deliberately separate from DURATION_PRESETS/threshold_s above, which are
# this device's own *alerting* threshold and stay unset (staleness tracking
# is opt-in, off by default - see default_staleness) for most devices.
DEFAULT_DISPLAY_THRESHOLD_S = 24 * 3600


def display_status(canonic_id: str, staleness_cfg: dict | None, now: float | None = None) -> dict:
    """A quiet, always-on freshness read for the Devices page - how old is
    the newest ping, regardless of whether this device has staleness
    alerting configured at all. Deliberately NOT compute_status(): that
    function only ever reports "stale" for a device with alerting opted in
    (enabled=True), so reusing it unmodified here would show every
    never-configured device as permanently "fresh" - actively misleading on
    a chip meant to always reflect the real fix age. Shares
    _newest_fix_time with compute_status so the two can never disagree about
    what counts as the newest fix."""
    now = time.time() if now is None else now
    last_fix_time = _newest_fix_time(canonic_id)
    if last_fix_time is None:
        return {"state": "unknown", "age_s": None, "threshold_s": None}
    threshold_s = (staleness_cfg or {}).get("threshold_s") or DEFAULT_DISPLAY_THRESHOLD_S
    age_s = now - last_fix_time
    return {"state": "stale" if age_s > threshold_s else "fresh", "age_s": age_s, "threshold_s": threshold_s}


def _alert_context(canonic_id: str, name: str, alias: str, status: dict) -> dict:
    return {
        "device_name": name or "",
        "device_alias": alias or name or "",
        "tracker_id": canonic_id,
        "threshold": format_duration(status["threshold_s"]),
        "age": format_duration(status["age_s"]),
    }


def check_device(canonic_id: str, device_cfg: dict, now: float | None = None):
    """Fires (or repeats/clears) a staleness alert for one device, if it's
    enabled/unmuted and its threshold has been crossed - the shared body
    both sweep_once (devices with no forwarding endpoints) and
    webui/scheduler.py's _poll_device (every other device, called inline on
    each of its own poll ticks instead of waiting for a separate pass) call
    per device."""
    now = time.time() if now is None else now
    staleness_cfg = latest_values_store.get_device_staleness(canonic_id)
    if not staleness_cfg or not staleness_cfg.get("enabled") or staleness_cfg.get("muted"):
        return

    name = device_cfg.get("google_name") or device_cfg.get("display_name") or canonic_id
    alias = device_cfg.get("display_name") or name
    status = compute_status(canonic_id, staleness_cfg, now=now)
    alert_active = bool(staleness_cfg.get("alert_active"))
    changed = False

    if status["is_stale"]:
        repeat_s = staleness_cfg.get("repeat_s")
        last_sent = staleness_cfg.get("last_alert_sent_at")
        should_fire = not alert_active or (repeat_s and (last_sent is None or now - last_sent >= repeat_s))
        if should_fire:
            template = staleness_cfg.get("message_template") or DEFAULT_MESSAGE_TEMPLATE
            message = render_template(template, _alert_context(canonic_id, name, alias, status))
            logger.warning("%s", message)
            staleness_cfg["alert_active"] = True
            staleness_cfg["last_alert_sent_at"] = now
            changed = True
    elif alert_active:
        logger.warning(
            "%s is reporting again (was stale for over %s)", alias, format_duration(status["threshold_s"])
        )
        staleness_cfg["alert_active"] = False
        staleness_cfg["last_alert_sent_at"] = None
        changed = True

    if changed:
        latest_values_store.set_device_staleness(canonic_id, staleness_cfg)


def sweep_once(now: float | None = None):
    """One pass over every device with no forwarding endpoints configured -
    the only ones left uncovered by scheduler.py's per-device poll loop
    calling check_device() inline on its own ticks (a device with endpoints
    skips this loop entirely, see the continue below, to avoid re-deriving
    the same check against the same data twice). Called on a timer by
    sweep_loop below, and directly by tests.

    Accepted gap: a device whose endpoints are all configured with an
    invalid cron expression never actually runs scheduler.py's poll loop
    either (it returns before ever ticking), so it's skipped here too and
    goes uncovered - rare enough in practice (the schedule editor's presets/
    builder make a genuinely invalid cron hard to produce by accident) that
    it isn't worth a cross-module check just to close it."""
    now = time.time() if now is None else now
    devices = config_store.all_devices()
    for canonic_id, device_cfg in devices.items():
        if device_cfg.get("endpoints"):
            continue
        check_device(canonic_id, device_cfg, now=now)
    check_general_outage(devices, now=now)


def check_general_outage(devices: dict | None = None, now: float | None = None):
    """Warns once when no polled tracker has a fix newer than the App
    Settings' general_outage_hours, and once more when one shows up again.
    Only devices with endpoints count: they're the ones scheduler.py
    actually polls, so a never-polled device can't make it look like an
    outage. A device that was never located is ignored, same as
    compute_status."""
    global _general_outage_active
    now = time.time() if now is None else now
    threshold_s = float(settings_store.load().get("general_outage_hours") or 0) * 3600
    if threshold_s <= 0:
        _general_outage_active = False
        return

    devices = config_store.all_devices() if devices is None else devices
    newest_time, newest_name = None, ""
    for canonic_id, device_cfg in devices.items():
        if not device_cfg.get("endpoints"):
            continue
        fix_time = _newest_fix_time(canonic_id)
        if fix_time is not None and (newest_time is None or fix_time > newest_time):
            newest_time = fix_time
            newest_name = device_cfg.get("display_name") or device_cfg.get("google_name") or canonic_id
    if newest_time is None:
        return

    age_s = now - newest_time
    if age_s > threshold_s:
        if not _general_outage_active:
            logger.warning(
                "No tracker has reported a new location in over %s (newest: %s, %s ago). "
                "Possible Google-side outage.",
                format_duration(threshold_s), newest_name, format_duration(age_s),
            )
            _general_outage_active = True
    elif _general_outage_active:
        logger.warning("Trackers are reporting again after a general outage (%s just reported)", newest_name)
        _general_outage_active = False


async def sweep_loop():
    """Runs sweep_once() on a timer - see its own docstring for which
    devices that actually still covers. Interval is a plain env var (see
    config.STALENESS_SWEEP_INTERVAL_S), not a live-editable Config-page
    setting: it governs how often a handful of never-polled devices get
    re-checked, not anything worth reconfiguring without a restart. Started
    from webui/main.py's lifespan alongside scheduler.start_all()."""
    while True:
        try:
            sweep_once()
        except Exception:
            logger.exception("Staleness sweep failed")
        await asyncio.sleep(max(60, config.STALENESS_SWEEP_INTERVAL_S))
