"""Every setting the app has, in one place: each one can come from an
environment variable or from config.yaml in the data dir (what the Config
page edits), and the environment variable always wins. Defaults apply when
neither is set.

Only bootstrap values stay environment-only, since they're needed before
config.yaml can be found or read: GFMT_DATA_DIR, GFMT_SECRETS_DIR,
SECRETS_ENCRYPTION_KEY, DEMO_MODE, the build info, and a few internal
paths - see webui/config.py.

"live" settings are read again on every use, so a Config page save applies
right away; "restart" ones are read once at startup (webui/config.py's
constants) and need the container restarted.

This module can't import webui.config (that one imports this one to build
its constants), so it finds config.yaml on its own - the same way config.py
does - unless config.py has already set APP_SETTINGS_PATH, which tests
override."""

import json
import logging
import os
import pathlib
import sys
from dataclasses import dataclass
from typing import Any

from webui.yaml_io import StoreUnreadable, read_yaml_dict, write_yaml_dict

logger = logging.getLogger("webui.settings")
_warned_env: set[tuple[str, str]] = set()

SECRET_MASK = "********"
_TRUE = {"1", "true", "yes", "on"}
_FALSE = {"0", "false", "no", "off", ""}


@dataclass(frozen=True)
class Setting:
    key: str          # config.yaml key
    env: str          # environment variable
    type: str         # int, float, bool, str, choice, json
    default: Any
    section: str
    label: str
    help: str = ""
    apply: str = "restart"   # "live" or "restart"
    secret: bool = False
    choices: tuple = ()


S = Setting
SETTINGS: list[Setting] = [
    # --- live ---
    S("query_throttle_max", "QUERY_THROTTLE_MAX", "int", 20, "Google API limits", "Max queries per window",
      apply="live"),
    S("query_throttle_window_s", "QUERY_THROTTLE_WINDOW_S", "float", 60.0, "Google API limits", "Window (seconds)",
      apply="live"),
    S("query_min_spread_s", "QUERY_MIN_SPREAD_S", "float", 1.0, "Google API limits", "Min. spread (seconds)",
      "0 turns a limit off.", apply="live"),
    S("apprise_urls", "APPRISE_URLS", "str", "", "Notifications", "Apprise URLs",
      "One per line, or comma-separated.", apply="live"),
    S("apprise_notify_level", "APPRISE_NOTIFY_LEVEL", "choice", "WARNING", "Notifications", "Minimum level",
      apply="live", choices=("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")),
    S("general_outage_hours", "GENERAL_OUTAGE_HOURS", "float", 0.0, "Notifications",
      "General outage alert after (hours)", "Warns when no tracker reported anything new for that long. 0 = off.",
      apply="live"),
    S("phone_status", "PHONE_STATUS", "bool", True, "Phones", "Ask the phone for its status on a manual Locate",
      "Battery, Wi-Fi, SIM and its own fix; the phone gets pinged.", apply="live"),
    S("lost_contact_phone_number", "LOST_CONTACT_PHONE_NUMBER", "str", "", "Lost mode contact", "Phone number",
      apply="live"),
    S("lost_contact_email", "LOST_CONTACT_EMAIL", "str", "", "Lost mode contact", "Email", apply="live"),
    S("lost_contact_message", "LOST_CONTACT_MESSAGE", "str", "", "Lost mode contact", "Message",
      "What a finder sees, unless a tracker's Manage section sets its own.", apply="live"),
    S("apple_anisette_url", "APPLE_ANISETTE_URL", "str", "", "Apple", "Anisette server URL",
      "Empty: generated inside this container.", apply="live"),
    S("semantic_location_map", "SEMANTIC_LOCATION_MAP", "json", {}, "Semantic places", "Semantic places",
      apply="live"),
    # --- restart ---
    S("default_poll_interval_s", "DEFAULT_POLL_INTERVAL_S", "int", 300, "Polling and locate",
      "Poll interval for a new device (s)"),
    S("locate_concurrency", "LOCATE_CONCURRENCY", "int", 5, "Polling and locate", "Parallel locates"),
    S("locate_timeout_s", "LOCATE_TIMEOUT_S", "int", 60, "Polling and locate", "Locate timeout (s)"),
    S("device_list_cache_ttl_s", "DEVICE_LIST_CACHE_TTL_S", "float", 24 * 3600.0, "Polling and locate",
      "Device list cache (s)"),
    S("staleness_sweep_interval_s", "STALENESS_SWEEP_INTERVAL_S", "int", 3600, "Polling and locate",
      "Alert check for devices without endpoints (s)"),
    S("eid_upload", "EID_UPLOAD", "choice", "on", "EID upload", "EID upload",
      "Keeps Google aware of your trackers' rotating IDs.", choices=("on", "dry-run", "off")),
    S("eid_upload_interval_s", "EID_UPLOAD_INTERVAL_S", "int", 24 * 3600, "EID upload", "Interval (s)"),
    S("eid_upload_drift_slots", "EID_UPLOAD_DRIFT_SLOTS", "int", 2, "EID upload", "Drift slots"),
    S("eid_upload_max_days", "EID_UPLOAD_MAX_DAYS", "int", 2, "EID upload", "Days of IDs per upload",
      "Keep longer than the interval."),
    S("update_check", "UPDATE_CHECK", "bool", True, "Updates", "Check for updates",
      "Asks GitHub every 6 h whether a newer image exists for this one's channel (dev or release), and sends a notification once per new version."),
    S("http_user", "HTTP_USER", "str", "", "Web access", "Basic Auth user"),
    S("http_password", "HTTP_PASSWORD", "str", "", "Web access", "Basic Auth password",
      "Both set: the whole UI asks for them.", secret=True),
    S("https_enabled", "HTTPS_ENABLED", "bool", False, "Web access", "Serve HTTPS (self-signed cert)"),
    S("gfmt_tls_cert_path", "GFMT_TLS_CERT_PATH", "str", "", "Web access", "TLS certificate file"),
    S("gfmt_tls_key_path", "GFMT_TLS_KEY_PATH", "str", "", "Web access", "TLS key file",
      "Both set: used instead of the self-signed cert."),
    S("trusted_origins", "TRUSTED_ORIGINS", "str", "", "Web access", "Other addresses of this web UI",
      "Comma-separated hostnames, only needed behind a proxy that changes the Host header."),
    S("gfmt_tls_san", "GFMT_TLS_SAN", "str", "", "Web access", "Extra cert hostnames/IPs",
      "Comma-separated, for the self-signed cert."),
    S("gfmt_tls_validity_days", "GFMT_TLS_VALIDITY_DAYS", "int", 825, "Web access", "Self-signed cert lifetime (days)"),
    S("forward_log_max_entries", "FORWARD_LOG_MAX_ENTRIES", "int", 1000, "Logs", "Forwarding log entries kept"),
    S("system_log_max_entries", "SYSTEM_LOG_MAX_ENTRIES", "int", 5000, "Logs", "System log entries kept"),
    S("gfmt_firmware_dir", "GFMT_FIRMWARE_DIR", "str", "", "Firmware", "Toolchain and builds folder",
      "Empty: next to the app."),
    S("gfmt_firmware_keep_builds", "GFMT_FIRMWARE_KEEP_BUILDS", "int", 5, "Firmware", "Builds kept"),
    S("gfmt_firmware_build_ttl_s", "GFMT_FIRMWARE_BUILD_TTL_S", "int", 30 * 24 * 3600, "Firmware",
      "Build max age (s)", "0 = no limit."),
    S("gfmt_firmware_build_timeout_s", "GFMT_FIRMWARE_BUILD_TIMEOUT_S", "int", 900, "Firmware", "Build timeout (s)"),
    S("gfmt_esp_idf_idle_ttl_s", "GFMT_ESP_IDF_IDLE_TTL_S", "int", 30 * 24 * 3600, "Firmware",
      "Remove idle toolchain after (s)", "0 = keep."),
    S("gfmt_esp_idf_provision_timeout_s", "GFMT_ESP_IDF_PROVISION_TIMEOUT_S", "int", 1800, "Firmware",
      "Toolchain install timeout (s)"),
    S("gfmt_browser_idle_timeout_s", "GFMT_BROWSER_IDLE_TIMEOUT_S", "int", 600, "Sign-in browser",
      "Close an idle sign-in after (s)"),
    S("gfmt_browser_download_timeout_s", "GFMT_BROWSER_DOWNLOAD_TIMEOUT_S", "int", 300, "Sign-in browser",
      "Browser download timeout (s)"),
    S("gfmt_browser_apt_idle_timeout_s", "GFMT_BROWSER_APT_IDLE_TIMEOUT_S", "int", 300, "Sign-in browser",
      "Package install idle timeout (s)"),
]
del S

BY_KEY: dict[str, Setting] = {s.key: s for s in SETTINGS}
SECTIONS: list[str] = list(dict.fromkeys(s.section for s in SETTINGS))


def _path() -> pathlib.Path:
    config = sys.modules.get("webui.config")
    path = getattr(config, "APP_SETTINGS_PATH", None)
    if path is not None:
        return path
    data_dir = os.environ.get("GFMT_DATA_DIR") or (pathlib.Path(__file__).parent / "data")
    return pathlib.Path(data_dir) / "config.yaml"


def _demo() -> bool:
    config = sys.modules.get("webui.config")
    return bool(getattr(config, "DEMO_MODE", os.environ.get("DEMO_MODE") == "1"))


def parse(setting: Setting, raw: Any) -> Any:
    """raw (a string from the environment or a form, or a YAML value) as the
    setting's type. Raises ValueError with a readable message."""
    name = setting.key
    if setting.type == "json":
        value = json.loads(raw) if isinstance(raw, str) else raw
        if not isinstance(value, dict):
            raise ValueError(f"{name} must be a mapping")
        return value
    if setting.type == "bool":
        if isinstance(raw, bool):
            return raw
        text = str(raw).strip().lower()
        if text in _TRUE:
            return True
        if text in _FALSE:
            return False
        raise ValueError(f"{name} must be true or false")
    if setting.type == "int":
        try:
            return int(str(raw).strip())
        except ValueError:
            raise ValueError(f"{name} must be a whole number") from None
    if setting.type == "float":
        try:
            return float(str(raw).strip())
        except ValueError:
            raise ValueError(f"{name} must be a number") from None
    text = "" if raw is None else str(raw).strip()
    if setting.type == "choice":
        value = text.upper() if all(c.isupper() for c in setting.choices) else text.lower()
        if value not in setting.choices:
            raise ValueError(f"{name} must be one of {', '.join(setting.choices)}")
        return value
    return text


def _env_value(setting: Setting) -> str | None:
    """The setting's environment variable, or None if it isn't set. An
    empty value counts as not set - compose files often pass VAR= through
    for optional settings."""
    value = os.environ.get(setting.env)
    return value if value not in (None, "") else None


def env_locked(key: str) -> bool:
    return _env_value(BY_KEY[key]) is not None


def file_ok() -> bool:
    return _demo() or read_yaml_dict(_path())[1]


def password_unknown() -> bool:
    """config.yaml is unreadable and had a password in it, so whether the web
    UI is meant to be locked can't be told anymore."""
    if file_ok() or env_locked("http_password"):
        return False
    try:
        return b"http_password:" in _path().read_bytes()
    except OSError:
        return True


def read_file() -> dict:
    """config.yaml as stored, with the old nested lost_contact flattened."""
    if _demo():
        return {}
    data, _ok = read_yaml_dict(_path())
    nested = data.pop("lost_contact", None)
    if isinstance(nested, dict):
        for part in ("phone_number", "message", "email"):
            data.setdefault(f"lost_contact_{part}", nested.get(part) or "")
    return data


def _resolve(setting: Setting, file_values: dict) -> tuple[Any, str]:
    env_value = _env_value(setting)
    if env_value is not None:
        try:
            return parse(setting, env_value), "env"
        except (ValueError, json.JSONDecodeError):
            # Falls back, a typo never takes the app down
            if (setting.env, env_value) not in _warned_env:
                _warned_env.add((setting.env, env_value))
                logger.warning("%s=%r isn't a valid value and is ignored (expected: %s)", setting.env, env_value,
                               ", ".join(setting.choices) or setting.type)
    if setting.key in file_values:
        try:
            return parse(setting, file_values[setting.key]), "file"
        except (ValueError, json.JSONDecodeError):
            pass
    default = setting.default
    return (dict(default) if isinstance(default, dict) else default), "default"


def effective(key: str) -> Any:
    return _resolve(BY_KEY[key], read_file())[0]


def load_all() -> dict:
    file_values = read_file()
    return {s.key: _resolve(s, file_values)[0] for s in SETTINGS}


def describe() -> list[dict]:
    """Every setting with its value and where it came from, for the Config
    page (secret values never leave as plain text)."""
    file_values = read_file()
    rows = []
    for s in SETTINGS:
        value, source = _resolve(s, file_values)
        rows.append({"setting": s, "value": value, "source": source,
                     "has_value": value not in ("", None, {}, [])})
    return rows


def save(values: dict) -> list[str]:
    """Writes the given values to config.yaml, skipping env-locked keys and
    dropping ones equal to the default. Keys not given keep what the file
    had. Returns the labels of "restart" settings whose effective value
    changed."""
    if _demo():
        return []
    if not file_ok():
        raise StoreUnreadable(_path())
    before = load_all()
    stored = read_file()
    for key, value in values.items():
        setting = BY_KEY.get(key)
        if setting is None or env_locked(key):
            continue
        if value == setting.default:
            stored.pop(key, None)
        else:
            stored[key] = value
    stored = {k: v for k, v in stored.items() if k in BY_KEY}
    write_yaml_dict(_path(), stored, private=True)
    after = load_all()
    return [BY_KEY[k].label for k in BY_KEY
            if BY_KEY[k].apply == "restart" and before[k] != after[k]]
