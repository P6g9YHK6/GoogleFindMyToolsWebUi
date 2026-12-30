"""Single on-disk file (devices.yaml) backing config_store.py,
device_location_store.py and latest_values_store.py. These used to be three
separate YAML files, all keyed by the same canonic device ID - genuinely
redundant, since every real operation is already scoped to one device. Now
one file, one lock, one shape:

{"schema_version": 1, "devices": {<canonic_id>: {
    "config": {...},          # config_store.py: display_name, endpoints
    "location": {...},        # device_location_store.py: locations, fetched_at
    "endpoint_state": {...},  # latest_values_store.py: keyed by endpoint URL
    "staleness": {...},       # latest_values_store.py
}}}

Each of the three modules above still owns its own sub-key and public API;
this module only owns the shared file, lock, and one-time migration from the
three pre-fusion files.
"""

import copy
import json
import threading
from collections.abc import Callable

from webui import config, demo_data, demo_mode
from webui.yaml_io import StoreUnreadable, read_yaml_dict, write_yaml_dict

_lock = threading.Lock()
_SCHEMA_VERSION = 1
_last_load_ok = True

_cached_data: dict | None = None
_cached_mtime_ns: int | None = None
_cached_path = None


def last_load_ok() -> bool:
    if demo_mode.is_demo_mode():
        return True
    return _last_load_ok


def _empty() -> dict:
    return {"schema_version": _SCHEMA_VERSION, "devices": {}}


def _migrate_legacy_forwarding() -> dict:
    data, _ok = read_yaml_dict(config.FORWARDING_CONFIG_PATH)
    if not data and config.FORWARDING_CONFIG_LEGACY_JSON_PATH.exists():
        try:
            with open(config.FORWARDING_CONFIG_LEGACY_JSON_PATH) as f:
                data = json.load(f)
        except (ValueError, OSError):
            data = {}
    devices = data.get("devices") if isinstance(data, dict) else None
    return devices if isinstance(devices, dict) else {}


def _legacy_files_ok() -> bool:
    for path in (config.FORWARDING_CONFIG_PATH, config.DEVICE_LOCATIONS_PATH, config.LATEST_VALUES_PATH):
        if not read_yaml_dict(path)[1]:
            return False
    if config.FORWARDING_CONFIG_PATH.exists() or not config.FORWARDING_CONFIG_LEGACY_JSON_PATH.exists():
        return True
    try:
        return isinstance(json.loads(config.FORWARDING_CONFIG_LEGACY_JSON_PATH.read_text(encoding="utf-8")), dict)
    except (ValueError, OSError):
        return False


def _migrate_legacy_files() -> dict | None:
    """One-time fold-in of the pre-fusion forwarding.yaml (or its own
    pre-YAML forwarding_config.json)/device_locations.yaml/latest_values.yaml
    into devices.yaml. Only runs when devices.yaml doesn't exist yet; every
    read after that hits it directly. Returns None (caller falls back to
    _empty()) if none of the legacy files exist either - a genuinely fresh
    install."""
    if not any(p.exists() for p in (
        config.FORWARDING_CONFIG_PATH, config.FORWARDING_CONFIG_LEGACY_JSON_PATH,
        config.DEVICE_LOCATIONS_PATH, config.LATEST_VALUES_PATH,
    )):
        return None

    forwarding = _migrate_legacy_forwarding()
    locations, _ok = read_yaml_dict(config.DEVICE_LOCATIONS_PATH)
    latest_values, _ok = read_yaml_dict(config.LATEST_VALUES_PATH)

    devices = {}
    for canonic_id in set(forwarding) | set(locations) | set(latest_values):
        entry = {}
        if canonic_id in forwarding:
            entry["config"] = forwarding[canonic_id]
        loc = locations.get(canonic_id) or {}
        if "locations" in loc:
            entry["location"] = {"locations": loc["locations"], "fetched_at": loc.get("fetched_at")}
        lv = dict(latest_values.get(canonic_id) or {})
        staleness = lv.pop("__staleness__", None)
        if lv:
            entry["endpoint_state"] = lv
        if staleness:
            entry["staleness"] = staleness
        devices[canonic_id] = entry

    data = {"schema_version": _SCHEMA_VERSION, "devices": devices}
    if not _legacy_files_ok():
        # Not written: devices.yaml would hide the broken file for good, and
        # with it whatever could still be repaired in there.
        global _last_load_ok
        _last_load_ok = False
        return data
    _write(data)
    return data


def _load_unlocked() -> dict:
    global _last_load_ok, _cached_data, _cached_mtime_ns, _cached_path
    path = config.DEVICES_PATH
    try:
        mtime_ns = path.stat().st_mtime_ns
    except OSError:
        mtime_ns = None
    if (
        mtime_ns is not None
        and _cached_data is not None
        and _cached_path == path
        and _cached_mtime_ns == mtime_ns
    ):
        return copy.deepcopy(_cached_data)
    if mtime_ns is None:
        config.DATA_DIR.mkdir(parents=True, exist_ok=True)
        _last_load_ok = True
        _cached_data = None
        return _migrate_legacy_files() or _empty()
    data, ok = read_yaml_dict(path)
    _last_load_ok = ok
    if not ok:
        _cached_data = None
        return _empty()
    data.setdefault("devices", {})
    data.setdefault("schema_version", _SCHEMA_VERSION)
    _cached_data, _cached_mtime_ns, _cached_path = copy.deepcopy(data), mtime_ns, path
    return data


def _save_unlocked(data: dict):
    """Callers have loaded the file just before, under the same lock."""
    if not _last_load_ok:
        raise StoreUnreadable(config.DEVICES_PATH)
    _write(data)


def _write(data: dict):
    global _cached_data, _cached_mtime_ns, _cached_path
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    write_yaml_dict(config.DEVICES_PATH, data)
    try:
        _cached_mtime_ns = config.DEVICES_PATH.stat().st_mtime_ns
    except OSError:
        _cached_data = None
        return
    _cached_data, _cached_path = copy.deepcopy(data), config.DEVICES_PATH


def load() -> dict:
    if demo_mode.is_demo_mode():
        # A fresh copy of the fixed seed every call, never the real file -
        # see webui/demo_data.py's module docstring for why this alone is
        # what makes a demo visitor's write echo back for one response only.
        return copy.deepcopy(demo_data.demo_devices_store())
    with _lock:
        return _load_unlocked()


def save(data: dict):
    if demo_mode.is_demo_mode():
        return  # hard no-op - see load() above
    with _lock:
        _load_unlocked()
        _save_unlocked(data)


def mutate_device(canonic_id: str, fn: Callable[[dict], None]) -> dict:
    """Read-modify-write a single device's entry under one lock. fn mutates
    the entry (a fresh copy, safe to modify in place) - only persists if fn
    actually changed something, and drops the entry entirely if fn leaves it
    empty. Returns the entry after fn runs."""
    if demo_mode.is_demo_mode():
        # Mutates a throwaway copy of the fixed seed - never written
        # anywhere, and never shared with the next request either (that
        # request's own load()/mutate_device() starts over from the same
        # seed) - see load() above and webui/demo_mode.py.
        devices = demo_data.demo_devices_store()["devices"]
        entry = copy.deepcopy(devices.get(canonic_id) or {})
        fn(entry)
        return entry
    with _lock:
        data = _load_unlocked()
        devices = data.setdefault("devices", {})
        before = devices.get(canonic_id)
        entry = copy.deepcopy(before) if before is not None else {}
        fn(entry)
        if entry != (before or {}):
            if entry:
                devices[canonic_id] = entry
            else:
                devices.pop(canonic_id, None)
            _save_unlocked(data)
        return entry


def mutate_devices(fn: Callable[[dict], None]) -> dict:
    """Like mutate_device, but fn gets the whole devices dict to mutate
    directly, in one locked read-modify-write pass - for operations that
    touch more than one device at once (e.g. config_store.save()'s
    full-replace), instead of one mutate_device() round trip per device."""
    if demo_mode.is_demo_mode():
        devices = demo_data.demo_devices_store()["devices"]
        fn(devices)
        return devices
    with _lock:
        data = _load_unlocked()
        devices = data.setdefault("devices", {})
        before = copy.deepcopy(devices)
        fn(devices)
        for canonic_id in [cid for cid, entry in devices.items() if not entry]:
            devices.pop(canonic_id, None)
        if devices != before:
            _save_unlocked(data)
        return devices
