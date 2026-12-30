import os
import pathlib
import time

# Settings come from webui/settings_registry.py: an environment variable
# wins, then config.yaml in the data dir (the Config page), then the
# default. Only bootstrap values below read the environment directly.
from webui import settings_registry as _settings

_s = _settings.effective

# noVNC/websockify run in this same container (webui/browser_provisioning.py),
# proxied through our own origin (webui/routers/vnc_proxy.py), not exposed directly.
BROWSER_NOVNC_URL = os.environ.get("BROWSER_NOVNC_URL", "http://localhost:6901")

# On-demand Chrome/Xvfb/noVNC stack - tmpfs, wiped on every container restart.
GFMT_BROWSER_RUNTIME_DIR = os.environ.get("GFMT_BROWSER_RUNTIME_DIR", "/run/gfmt-browser")
# How long an idle login attempt runs before the provisioned stack tears back down.
GFMT_BROWSER_IDLE_TIMEOUT_S = _s("gfmt_browser_idle_timeout_s")
# urlretrieve has no timeout of its own - without this a blocked path to
# storage.googleapis.com hangs the sign-in flow forever with no error.
GFMT_BROWSER_DOWNLOAD_TIMEOUT_S = _s("gfmt_browser_download_timeout_s")
# Idle timeout, not total duration - apt-get/dpkg (browser_stack.py) can
# legitimately run long as long as it's still producing output; this only
# fires once it goes fully quiet (dead mirror, stuck dpkg lock).
GFMT_BROWSER_APT_IDLE_TIMEOUT_S = _s("gfmt_browser_apt_idle_timeout_s")
DEFAULT_POLL_INTERVAL_S = _s("default_poll_interval_s")
# How long a device-list fetch is cached before re-fetching -
# webui/device_list_cache.py. The Devices/Forwarding Settings pages both
# read through this one shared slot, so a plain page load never re-queries
# Google - 24h, same as the account's own device list rarely changing shape
# minute to minute - and each of those pages' own "Refresh" button
# (webui/routers/devices.py's /devices/refresh) bypasses it on demand.
DEVICE_LIST_CACHE_TTL_S = _s("device_list_cache_ttl_s")
LOCATE_CONCURRENCY = _s("locate_concurrency")
LOCATE_TIMEOUT_S = _s("locate_timeout_s")
# How often webui/staleness.py's sweep re-checks a device with no forwarding
# endpoints configured - the only ones it still covers, since a device with
# endpoints gets the same check inline on every one of scheduler.py's own
# poll ticks instead (see staleness.py's module docstring).
STALENESS_SWEEP_INTERVAL_S = _s("staleness_sweep_interval_s")
# Experimental stand-in for the owner's Android phone uploading upcoming
# tracker EIDs (see webui/eid_upload.py): "off", "dry-run" (log only) or "on".
EID_UPLOAD = _s("eid_upload")
EID_UPLOAD_INTERVAL_S = _s("eid_upload_interval_s")
EID_UPLOAD_DRIFT_SLOTS = _s("eid_upload_drift_slots")
EID_UPLOAD_MAX_DAYS = _s("eid_upload_max_days")
# Footer "Update available" chip, see webui/update_check.py.
UPDATE_CHECK = _s("update_check")

# Account-wide throttle for every blocking call to Google's backend - see
# webui/deps.py's run_blocking. At most QUERY_THROTTLE_MAX requests per
# rolling QUERY_THROTTLE_WINDOW_S window, plus QUERY_MIN_SPREAD_S seconds
# between any two. Over either limit waits its turn rather than failing. 0
# disables that limit.
QUERY_THROTTLE_MAX = _s("query_throttle_max")
QUERY_THROTTLE_WINDOW_S = _s("query_throttle_window_s")
QUERY_MIN_SPREAD_S = _s("query_min_spread_s")

# If both set, the whole web UI (incl. the WebSocket) requires HTTP Basic Auth.
HTTP_USER = _s("http_user") or None
HTTP_PASSWORD = _s("http_password") or None
# config.yaml broke and had a password in it, see webui/auth_middleware.py.
PASSWORD_UNKNOWN = _settings.password_unknown()
# Hostnames this UI is reached by when a proxy hides them, comma-separated.
TRUSTED_ORIGINS = _s("trusted_origins") or None

# Opt-in self-signed HTTPS - see webui/tls.py. Exact "1" match, not truthy-string,
# so HTTPS_ENABLED=0 can't accidentally enable it.
HTTPS_ENABLED = _s("https_enabled")

# Public-showcase demo mode - see webui/demo_mode.py.
DEMO_MODE = os.environ.get("DEMO_MODE") == "1"
# Bring-your-own-cert - if either is set, webui/tls.py requires both files to
# exist (fails loudly instead of silently falling back to self-signed).
GFMT_TLS_CERT_PATH = _s("gfmt_tls_cert_path") or None
GFMT_TLS_KEY_PATH = _s("gfmt_tls_key_path") or None
# Extra SANs (comma-separated) for the generated self-signed cert, beyond
# localhost/127.0.0.1/::1 - set to your LAN hostname/IP if you use either.
GFMT_TLS_SAN = _s("gfmt_tls_san") or None
# Apple's ATS hard-caps accepted cert validity at 825 days, even for a
# manually-trusted one - longer just silently fails in Safari/iOS/macOS.
GFMT_TLS_VALIDITY_DAYS = _s("gfmt_tls_validity_days")

DATA_DIR = pathlib.Path(os.environ.get("GFMT_DATA_DIR") or (pathlib.Path(__file__).parent / "data"))

# One file, keyed by canonic device ID - see webui/device_store.py.
# FORWARDING_CONFIG_PATH/DEVICE_LOCATIONS_PATH/LATEST_VALUES_PATH/their legacy
# JSON below are the pre-fusion locations, read once to migrate then unused.
DEVICES_PATH = DATA_DIR / "devices.yaml"
FORWARDING_CONFIG_PATH = DATA_DIR / "forwarding.yaml"
FORWARDING_CONFIG_LEGACY_JSON_PATH = DATA_DIR / "forwarding_config.json"
FORWARD_LOG_PATH = DATA_DIR / "forward.log"
# When webui/eid_upload.py last uploaded, so a restart doesn't upload again early.
EID_UPLOAD_STATE_PATH = DATA_DIR / "eid_upload_state.yaml"
FORWARD_LOG_LEGACY_JSON_PATH = DATA_DIR / "forward_log.json"
FORWARD_LOG_MAX_ENTRIES = _s("forward_log_max_entries")
APP_SETTINGS_PATH = DATA_DIR / "config.yaml"

# Every INFO-or-above log record app-wide - see webui/log_capture.py.
SYSTEM_LOG_PATH = DATA_DIR / "system.log"
SYSTEM_LOG_MAX_ENTRIES = _s("system_log_max_entries")

DEVICE_LOCATIONS_PATH = DATA_DIR / "device_locations.yaml"
LATEST_VALUES_PATH = DATA_DIR / "latest_values.yaml"

# Every advertisement key ever produced by /register - see webui/firmware_store.py.
# Safe to persist: the public EID, not the private eik.
REGISTERED_TRACKERS_PATH = DATA_DIR / "registered_trackers.yaml"

# A cold ESP-IDF build can take several minutes - see webui/firmware_build.py.
GFMT_FIRMWARE_BUILD_TIMEOUT_S = _s("gfmt_firmware_build_timeout_s")

# On-demand ESP-IDF toolchain (webui/esp_idf_provisioning.py) and the
# throwaway firmware-build sandboxes (webui/firmware_build.py) live under
# their own directory, deliberately separate from DATA_DIR: together they're
# several GB and entirely rebuildable, so they don't belong in the volume
# you're expected to back up. In the Docker image (docker/web/Dockerfile)
# this is /firmware, which is NOT mounted by default - it sits in the
# container's own writable layer, so a container replace wipes it and the
# next build re-provisions the toolchain from scratch. Users who want it to
# survive replaces can mount an optional volume there (docker-compose.yml,
# the Unraid template). First provisioning is still only paid once per
# directory (marker check in esp_idf_provisioning.py), not per build.
GFMT_FIRMWARE_DIR = pathlib.Path(_s("gfmt_firmware_dir") or (pathlib.Path(__file__).parent / "firmware"))

# Keep at most this many recent build sandboxes (firmware_build.py's
# prune_old_builds deletes the rest on every build and at startup) - bounds
# growth from repeat/flash-happy building.
GFMT_FIRMWARE_KEEP_BUILDS = _s("gfmt_firmware_keep_builds")
# Also delete a build sandbox once it's sat around this long, even if under
# the keep-count - catches a build-and-forget volume that would otherwise hug
# ~170MB x the count forever. Seconds, 0 disables the age sweep. 30 days.
GFMT_FIRMWARE_BUILD_TTL_S = _s("gfmt_firmware_build_ttl_s")
# If the provisioned toolchain goes unused this long, the next startup (or
# build) removes it to reclaim space - the marker-based is_provisioned()
# check re-provisions it automatically on the next build. Seconds, 0 keeps it
# indefinitely. 30 days.
GFMT_ESP_IDF_IDLE_TTL_S = _s("gfmt_esp_idf_idle_ttl_s")
GFMT_ESP_IDF_DIR = GFMT_FIRMWARE_DIR / "esp-idf"
GFMT_ESP_IDF_TOOLS_DIR = GFMT_FIRMWARE_DIR / "esp-idf-tools"
# Only paid once per directory, not per build - generous for a slow connection.
GFMT_ESP_IDF_PROVISION_TIMEOUT_S = _s("gfmt_esp_idf_provision_timeout_s")

# Only used when GFMT_TLS_CERT_PATH/GFMT_TLS_KEY_PATH above aren't set.
TLS_CERT_PATH = DATA_DIR / "tls_cert.pem"
TLS_KEY_PATH = DATA_DIR / "tls_key.pem"

# Baked in at image build time - docker/web/Dockerfile writes these to
# .build_info (not just an ENV - see that file's own comment on why), which
# .github/workflows/docker-publish.yml's --build-arg values flow into. "dev"
# = local build, no --build-arg, or a plain `python -m webui.serve` outside
# Docker entirely (no .build_info file at all, falls back to the env vars
# below, same as before this file existed).
def _read_build_info() -> tuple[str, str, str]:
    build_info_path = pathlib.Path(__file__).resolve().parent.parent / ".build_info"
    try:
        lines = build_info_path.read_text().splitlines()
    except OSError:
        lines = []
    sha = lines[0] if len(lines) > 0 and lines[0] else os.environ.get("GFMT_BUILD_SHA", "dev")
    date = lines[1] if len(lines) > 1 else os.environ.get("GFMT_BUILD_DATE", "")
    branch = lines[2] if len(lines) > 2 else os.environ.get("GFMT_BUILD_BRANCH", "")
    return sha, date, branch


GFMT_BUILD_SHA, GFMT_BUILD_DATE, GFMT_BUILD_BRANCH = _read_build_info()

APP_START_TIME = time.monotonic()

# Process-wide DEMO_MODE network backstop - imported here (before virtually
# everything else) rather than in main.py's lifespan. No-op when unset.
from webui import demo_network_guard  # noqa: E402

demo_network_guard.install(DEMO_MODE)
