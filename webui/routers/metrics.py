"""Plain-text Prometheus exposition format at /metrics, hand-rolled rather
than pulling in the prometheus_client dependency for a handful of gauges.

Everything here is derived on each scrape from state the app already keeps
(the bounded forward/system logs, the query gate, the forwarding config) -
nothing new is persisted, and nothing here does any actual work beyond
counting what's already in memory or on disk.
"""

import time
from collections.abc import Sequence

from fastapi import APIRouter, Response

from webui import apple_findmy, config, demo_mode, device_store, eid_upload, staleness, system_log_store
from webui.auth_state import is_logged_in
from webui.deps import query_gate
from webui.forwarders import config_store, latest_values_store, log_store

router = APIRouter()

_FORWARD_STATUSES = ("ok", "error", "skipped")
_SYSTEM_LEVELS = ("info", "warning", "error", "critical")


def _forward_status_bucket(status: str) -> str:
    if status == "ok":
        return "ok"
    if status.startswith("error"):
        return "error"
    return "skipped"


def _label(value) -> str:
    """A Prometheus label value: backslash, quote and newline escaped."""
    return str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def _series(lines: list[str], name: str, help_text: str, kind: str, samples: Sequence[tuple[dict, float]]) -> None:
    if not samples:
        return
    lines += [f"# HELP {name} {help_text}", f"# TYPE {name} {kind}"]
    for labels, value in samples:
        rendered = ",".join(f'{k}="{_label(v)}"' for k, v in labels.items())
        lines.append(f"{name}{{{rendered}}} {value:g}" if rendered else f"{name} {value:g}")
    lines.append("")


def _device_metrics(lines: list[str]) -> None:
    """Per device and per endpoint, from what devices.yaml already holds:
    the last fix, the phone's battery, the locate counters, the encryption
    status, and each endpoint's last forward."""
    fix_time, fix_accuracy, polled, battery, locates, reports, crypto_ok = [], [], [], [], [], [], []
    forward_time, forward_ok = [], []
    for canonic_id, entry in (device_store.load().get("devices") or {}).items():
        cfg = entry.get("config") or {}
        device = {"device": cfg.get("display_name") or cfg.get("google_name") or canonic_id, "id": canonic_id}

        location = entry.get("location") or {}
        fixes = [loc for loc in location.get("locations") or [] if loc.get("time") and loc.get("latitude") is not None]
        if fixes:
            newest = max(fixes, key=lambda loc: loc["time"])
            fix_time.append((device, newest["time"]))
            if newest.get("accuracy"):
                fix_accuracy.append((device, float(newest["accuracy"])))
            pct = next((loc.get("battery_pct") for loc in fixes if loc.get("battery_pct") is not None), None)
            if pct is not None:
                battery.append((device, pct))
        if location.get("fetched_at"):
            polled.append((device, location["fetched_at"]))

        stats = entry.get("stats") or {}
        for key in ("locates", "empty", "failed"):
            if key in stats:
                locates.append(({**device, "result": key}, stats[key]))
        for key in ("own", "crowdsourced", "aggregated", "semantic", "phone", "apple"):
            if key in stats:
                reports.append(({**device, "kind": key}, stats[key]))

        crypto = (entry.get("crypto") or {}).get("state")
        if crypto:
            crypto_ok.append((device, 1 if crypto == "ok" else 0))

        for index, endpoint in enumerate(cfg.get("endpoints") or []):
            if not isinstance(endpoint, dict):
                continue
            state = latest_values_store.get_endpoint_state(canonic_id, endpoint.get("url", ""))
            labels = {**device, "endpoint": endpoint.get("alias") or f"endpoint {index + 1}"}
            if state.get("last_forward_time"):
                forward_time.append((labels, state["last_forward_time"]))
            status = state.get("last_forward_status")
            if status:
                forward_ok.append((labels, 1 if status == "ok" else 0))

    _series(lines, "gfmt_device_last_fix_timestamp_seconds", "Time of the newest stored fix per device.", "gauge", fix_time)
    _series(lines, "gfmt_device_last_fix_accuracy_meters", "Accuracy radius of the newest stored fix.", "gauge", fix_accuracy)
    _series(lines, "gfmt_device_last_polled_timestamp_seconds", "When this app last fetched the device's location.", "gauge", polled)
    _series(lines, "gfmt_device_battery_percent", "Battery level a phone reported on its last status request.", "gauge", battery)
    _series(lines, "gfmt_device_locates_total", "Locates by outcome, since the device's counters were last reset.", "counter", locates)
    _series(lines, "gfmt_device_reports_total", "Location reports received, by kind.", "counter", reports)
    _series(lines, "gfmt_device_encryption_ok", "Whether the device's reports decrypted on the last locate that returned any.", "gauge", crypto_ok)
    _series(lines, "gfmt_endpoint_last_forward_timestamp_seconds", "Time of each endpoint's last forward attempt.", "gauge", forward_time)
    _series(lines, "gfmt_endpoint_last_forward_ok", "Whether each endpoint's last forward succeeded.", "gauge", forward_ok)


def _render(apple_signed_in: bool | None = None) -> str:
    lines = [
        "# HELP gfmt_uptime_seconds Seconds since this process started.",
        "# TYPE gfmt_uptime_seconds counter",
        f"gfmt_uptime_seconds {time.monotonic() - config.APP_START_TIME:.0f}",
        "",
        "# HELP gfmt_logged_in Whether a Google account is currently signed in (1) or not (0).",
        "# TYPE gfmt_logged_in gauge",
        f"gfmt_logged_in {1 if is_logged_in() else 0}",
        "",
        "# HELP gfmt_demo_mode Whether this instance is running in demo mode (1) or not (0) - "
        "see DEMO_MODE. Every other gauge above/below reflects the fixed demo dataset when this is 1.",
        "# TYPE gfmt_demo_mode gauge",
        f"gfmt_demo_mode {1 if demo_mode.is_demo_mode() else 0}",
        "",
        "# HELP gfmt_query_gate_waiting Requests currently queued behind the account-wide throttle.",
        "# TYPE gfmt_query_gate_waiting gauge",
        f"gfmt_query_gate_waiting {query_gate.waiting}",
        "",
    ]

    devices = config_store.all_devices()
    endpoint_count = sum(len(d.get("endpoints", [])) for d in devices.values())
    lines += [
        "# HELP gfmt_devices_configured Devices with at least one forwarding endpoint configured.",
        "# TYPE gfmt_devices_configured gauge",
        f"gfmt_devices_configured {len(devices)}",
        "",
        "# HELP gfmt_forwarding_endpoints_configured Forwarding endpoints configured across all devices.",
        "# TYPE gfmt_forwarding_endpoints_configured gauge",
        f"gfmt_forwarding_endpoints_configured {endpoint_count}",
        "",
    ]

    # Counts every entry the bounded forward/system logs currently retain
    # (see webui/forwarders/log_store.py / webui/system_log_store.py for the
    # cap) - not a running total since process start, and not unbounded
    # history either, just "what's visible on the Logs page right now".
    forward_counts = dict.fromkeys(_FORWARD_STATUSES, 0)
    for entry in log_store.recent_entries(limit=config.FORWARD_LOG_MAX_ENTRIES):
        forward_counts[_forward_status_bucket(entry["status"])] += 1

    lines += [
        "# HELP gfmt_forward_log_entries Forwarding Log entries currently retained, by outcome.",
        "# TYPE gfmt_forward_log_entries gauge",
    ]
    for status, count in forward_counts.items():
        lines.append(f'gfmt_forward_log_entries{{status="{status}"}} {count}')
    lines.append("")

    system_counts = dict.fromkeys(_SYSTEM_LEVELS, 0)
    for entry in system_log_store.recent_entries(limit=config.SYSTEM_LOG_MAX_ENTRIES):
        level = entry["level"].lower()
        system_counts[level] = system_counts.get(level, 0) + 1

    lines += [
        "# HELP gfmt_system_log_entries System Log entries currently retained, by level.",
        "# TYPE gfmt_system_log_entries gauge",
    ]
    for level, count in system_counts.items():
        lines.append(f'gfmt_system_log_entries{{level="{level}"}} {count}')
    lines.append("")

    # Same compute_status() every device card's Alerts disclosure itself
    # calls (see webui/routers/devices.py) - can't disagree with what the
    # Devices page shows. Only devices with tracking actually turned on are
    # counted at all; "stale" here always implies "enabled".
    stale_count = 0
    for canonic_id in config_store.all_devices():
        staleness_cfg = latest_values_store.get_device_staleness(canonic_id)
        if not staleness_cfg.get("enabled"):
            continue
        if staleness.compute_status(canonic_id, staleness_cfg)["is_stale"]:
            stale_count += 1

    lines += [
        "# HELP gfmt_stale_devices_total Devices currently past their configured staleness threshold.",
        "# TYPE gfmt_stale_devices_total gauge",
        f"gfmt_stale_devices_total {stale_count}",
        "",
    ]

    _series(lines, "gfmt_build_info", "Build of the running image.", "gauge", [(
        {"sha": config.GFMT_BUILD_SHA if config.GFMT_BUILD_SHA == "dev" else config.GFMT_BUILD_SHA[:7],
         "branch": config.GFMT_BUILD_BRANCH or "unknown"}, 1,
    )])
    if apple_signed_in is not None:
        _series(lines, "gfmt_apple_signed_in", "Whether an Apple account is signed in for Find My.", "gauge",
                [({}, 1 if apple_signed_in else 0)])
    last_upload = eid_upload.last_upload_at()
    if last_upload:
        _series(lines, "gfmt_eid_upload_last_timestamp_seconds", "When tracker EIDs were last uploaded to Google.",
                "gauge", [({}, last_upload)])
    if not demo_mode.is_demo_mode():
        _device_metrics(lines)

    return "\n".join(lines)


@router.get("/metrics")
async def metrics():
    apple = None
    if not demo_mode.is_demo_mode():
        try:
            apple = (await apple_findmy.status()).get("state") == "signed_in"
        except Exception:  # noqa: BLE001 - a scrape never fails over Apple
            apple = None
    return Response(_render(apple), media_type="text/plain; version=0.0.4; charset=utf-8")
