"""Per-device locate counters for the Devices page's Details section: how
many locates ran, how they ended, and what kind of reports came back. Kept
in devices.yaml under each device's "stats" sub-key, bumped by
webui/deps.py's locate_device, cleared by the Reset button."""

import time

from webui import device_store

# (key, label) in display order.
FIELDS: list[tuple[str, str]] = [
    ("locates", "Locates"),
    ("empty", "No report"),
    ("failed", "Failed"),
    ("own", "Own reports"),
    ("crowdsourced", "Crowdsourced"),
    ("aggregated", "Aggregated"),
    ("semantic", "Semantic"),
    ("phone", "Phone's own fix"),
    ("apple", "Apple Find My"),
]

_STATUS_KEYS = {"CROWDSOURCED": "crowdsourced", "AGGREGATED": "aggregated", "SEMANTIC": "semantic", "PHONE": "phone", "APPLE": "apple"}


def _bump(canonic_id: str, counts: dict[str, int]) -> None:
    def _mutate(entry: dict) -> None:
        stats = entry.setdefault("stats", {"since": int(time.time())})
        for key, n in counts.items():
            if n:
                stats[key] = stats.get(key, 0) + n

    device_store.mutate_device(canonic_id, _mutate)


def record_result(canonic_id: str, locations: list[dict]) -> None:
    counts = {"locates": 1, "empty": 0 if locations else 1}
    for loc in locations:
        key = _STATUS_KEYS.get(loc.get("status") or "")
        if key is None:
            key = "own" if loc.get("is_own_report") else "crowdsourced"
        counts[key] = counts.get(key, 0) + 1
    _bump(canonic_id, counts)


def record_failure(canonic_id: str) -> None:
    _bump(canonic_id, {"locates": 1, "failed": 1})


def get(canonic_id: str) -> dict | None:
    entry = device_store.load().get("devices", {}).get(canonic_id) or {}
    return entry.get("stats")


def reset(canonic_id: str) -> None:
    device_store.mutate_device(canonic_id, lambda entry: entry.pop("stats", None))
