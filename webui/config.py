import os
import pathlib
import time

# noVNC/websockify run in this same container (webui/browser_provisioning.py),
# proxied through our own origin (webui/routers/vnc_proxy.py), not exposed directly.
BROWSER_NOVNC_URL = os.environ.get("BROWSER_NOVNC_URL", "http://localhost:6901")

# On-demand Chrome/Xvfb/noVNC stack - tmpfs, wiped on every container restart.
GFMT_BROWSER_RUNTIME_DIR = os.environ.get("GFMT_BROWSER_RUNTIME_DIR", "/run/gfmt-browser")
# How long an idle login attempt runs before the provisioned stack tears back down.
GFMT_BROWSER_IDLE_TIMEOUT_S = int(os.environ.get("GFMT_BROWSER_IDLE_TIMEOUT_S", "600"))
# urlretrieve has no timeout of its own - without this a blocked path to
# storage.googleapis.com hangs the sign-in flow forever with no error.
GFMT_BROWSER_DOWNLOAD_TIMEOUT_S = int(os.environ.get("GFMT_BROWSER_DOWNLOAD_TIMEOUT_S", "300"))
# Idle timeout, not total duration - apt-get/dpkg (browser_stack.py) can
# legitimately run long as long as it's still producing output; this only
# fires once it goes fully quiet (dead mirror, stuck dpkg lock).
GFMT_BROWSER_APT_IDLE_TIMEOUT_S = int(os.environ.get("GFMT_BROWSER_APT_IDLE_TIMEOUT_S", "300"))
DEFAULT_POLL_INTERVAL_S = int(os.environ.get("DEFAULT_POLL_INTERVAL_S", "300"))
# How long a device-list fetch is cached before re-fetching -
# webui/device_list_cache.py. The Devices/Forwarding Settings pages both
# read through this one shared slot, so a plain page load never re-queries
# Google - 24h, same as the account's own device list rarely changing shape
# minute to minute - and each of those pages' own "Refresh" button
# (webui/routers/devices.py's /devices/refresh) bypasses it on demand.
DEVICE_LIST_CACHE_TTL_S = float(os.environ.get("DEVICE_LIST_CACHE_TTL_S", str(24 * 3600)))
LOCATE_CONCURRENCY = int(os.environ.get("LOCATE_CONCURRENCY", "5"))
LOCATE_TIMEOUT_S = int(os.environ.get("LOCATE_TIMEOUT_S", "60"))
# How often webui/staleness.py's sweep re-checks a device with no forwarding
# endpoints configured - the only ones it still covers, since a device with
# endpoints gets the same check inline on every one of scheduler.py's own
# poll ticks instead (see staleness.py's module docstring).
STALENESS_SWEEP_INTERVAL_S = int(os.environ.get("STALENESS_SWEEP_INTERVAL_S", "3600"))
# Experimental stand-in for the owner's Android phone uploading upcoming
# tracker EIDs (see webui/eid_upload.py): "off", "dry-run" (log only) or "on".
EID_UPLOAD = os.environ.get("EID_UPLOAD", "on").strip().lower()
EID_UPLOAD_INTERVAL_S = int(os.environ.get("EID_UPLOAD_INTERVAL_S", str(24 * 3600)))
EID_UPLOAD_DRIFT_SLOTS = int(os.environ.get("EID_UPLOAD_DRIFT_SLOTS", "2"))

# Account-wide throttle for every blocking call to Google's backend - see
# webui/deps.py's run_blocking. At most QUERY_THROTTLE_MAX requests per
# rolling QUERY_THROTTLE_WINDOW_S window, plus QUERY_MIN_SPREAD_S seconds
# between any two. Over either limit waits its turn rather than failing. 0
# disables that limit.
QUERY_THROTTLE_MAX = int(os.environ.get("QUERY_THROTTLE_MAX", "20"))
QUERY_THROTTLE_WINDOW_S = float(os.environ.get("QUERY_THROTTLE_WINDOW_S", "60"))
QUERY_MIN_SPREAD_S = float(os.environ.get("QUERY_MIN_SPREAD_S", "1"))

# If both set, the whole web UI (incl. the WebSocket) requires HTTP Basic Auth.
HTTP_USER = os.environ.get("HTTP_USER")
HTTP_PASSWORD = os.environ.get("HTTP_PASSWORD")

# Opt-in self-signed HTTPS - see webui/tls.py. Exact "1" match, not truthy-string,
# so HTTPS_ENABLED=0 can't accidentally enable it.
HTTPS_ENABLED = os.environ.get("HTTPS_ENABLED") == "1"

# Public-showcase demo mode - see webui/demo_mode.py.
DEMO_MODE = os.environ.get("DEMO_MODE") == "1"
# Bring-your-own-cert - if either is set, webui/tls.py requires both files to
# exist (fails loudly instead of silently falling back to self-signed).
GFMT_TLS_CERT_PATH = os.environ.get("GFMT_TLS_CERT_PATH")
GFMT_TLS_KEY_PATH = os.environ.get("GFMT_TLS_KEY_PATH")
# Extra SANs (comma-separated) for the generated self-signed cert, beyond
# localhost/127.0.0.1/::1 - set to your LAN hostname/IP if you use either.
GFMT_TLS_SAN = os.environ.get("GFMT_TLS_SAN")
# Apple's ATS hard-caps accepted cert validity at 825 days, even for a
# manually-trusted one - longer just silently fails in Safari/iOS/macOS.
GFMT_TLS_VALIDITY_DAYS = int(os.environ.get("GFMT_TLS_VALIDITY_DAYS", "825"))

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
FORWARD_LOG_MAX_ENTRIES = int(os.environ.get("FORWARD_LOG_MAX_ENTRIES", "1000"))
APP_SETTINGS_PATH = DATA_DIR / "config.yaml"

# Every INFO-or-above log record app-wide - see webui/log_capture.py.
SYSTEM_LOG_PATH = DATA_DIR / "system.log"
SYSTEM_LOG_MAX_ENTRIES = int(os.environ.get("SYSTEM_LOG_MAX_ENTRIES", "5000"))

DEVICE_LOCATIONS_PATH = DATA_DIR / "device_locations.yaml"
LATEST_VALUES_PATH = DATA_DIR / "latest_values.yaml"

# Every advertisement key ever produced by /register - see webui/firmware_store.py.
# Safe to persist: the public EID, not the private eik.
REGISTERED_TRACKERS_PATH = DATA_DIR / "registered_trackers.yaml"

# A cold ESP-IDF build can take several minutes - see webui/firmware_build.py.
GFMT_FIRMWARE_BUILD_TIMEOUT_S = int(os.environ.get("GFMT_FIRMWARE_BUILD_TIMEOUT_S", "900"))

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
GFMT_FIRMWARE_DIR = pathlib.Path(os.environ.get("GFMT_FIRMWARE_DIR") or (pathlib.Path(__file__).parent / "firmware"))

# Keep at most this many recent build sandboxes (firmware_build.py's
# prune_old_builds deletes the rest on every build and at startup) - bounds
# growth from repeat/flash-happy building.
GFMT_FIRMWARE_KEEP_BUILDS = int(os.environ.get("GFMT_FIRMWARE_KEEP_BUILDS", "5"))
# Also delete a build sandbox once it's sat around this long, even if under
# the keep-count - catches a build-and-forget volume that would otherwise hug
# ~170MB x the count forever. Seconds, 0 disables the age sweep. 30 days.
GFMT_FIRMWARE_BUILD_TTL_S = int(os.environ.get("GFMT_FIRMWARE_BUILD_TTL_S", str(30 * 24 * 3600)))
# If the provisioned toolchain goes unused this long, the next startup (or
# build) removes it to reclaim space - the marker-based is_provisioned()
# check re-provisions it automatically on the next build. Seconds, 0 keeps it
# indefinitely. 30 days.
GFMT_ESP_IDF_IDLE_TTL_S = int(os.environ.get("GFMT_ESP_IDF_IDLE_TTL_S", str(30 * 24 * 3600)))
GFMT_ESP_IDF_DIR = GFMT_FIRMWARE_DIR / "esp-idf"
GFMT_ESP_IDF_TOOLS_DIR = GFMT_FIRMWARE_DIR / "esp-idf-tools"
# Only paid once per directory, not per build - generous for a slow connection.
GFMT_ESP_IDF_PROVISION_TIMEOUT_S = int(os.environ.get("GFMT_ESP_IDF_PROVISION_TIMEOUT_S", "1800"))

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
