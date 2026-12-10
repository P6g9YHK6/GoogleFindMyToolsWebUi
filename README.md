<p align="center">
  <img src="webui/static/logo.png" alt="GoogleFindMyToolsWebUi logo" width="160">
</p>

# GoogleFindMyToolsWebUi

[![Lint and test](https://github.com/P6g9YHK6/GoogleFindMyToolsWebUi/actions/workflows/test.yml/badge.svg)](https://github.com/P6g9YHK6/GoogleFindMyToolsWebUi/actions/workflows/test.yml)
[![Docker](https://github.com/P6g9YHK6/GoogleFindMyToolsWebUi/actions/workflows/docker-publish.yml/badge.svg)](https://github.com/P6g9YHK6/GoogleFindMyToolsWebUi/actions/workflows/docker-publish.yml)
[![Firmware build](https://github.com/P6g9YHK6/GoogleFindMyToolsWebUi/actions/workflows/build-firmware-zephyr.yml/badge.svg)](https://github.com/P6g9YHK6/GoogleFindMyToolsWebUi/actions/workflows/build-firmware-zephyr.yml)
[![License](https://img.shields.io/github/license/P6g9YHK6/GoogleFindMyToolsWebUi)](LICENSE)
[![GHCR](https://img.shields.io/badge/ghcr.io-googlefindmytools-blue?logo=docker)](https://github.com/users/P6g9YHK6/packages/container/package/googlefindmytools)
[![Pulls](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fgithub.com%2Fipitio%2Fbackage%2Fraw%2Findex%2FP6g9YHK6%2FGoogleFindMyToolsWebUi%2Fgooglefindmytools.json&query=%24.downloads&logo=docker&label=pulls)](https://github.com/users/P6g9YHK6/packages/container/package/googlefindmytools)
[![Last commit](https://img.shields.io/github/last-commit/P6g9YHK6/GoogleFindMyToolsWebUi/dev)](https://github.com/P6g9YHK6/GoogleFindMyToolsWebUi/commits/dev)
[![Dependabot](https://img.shields.io/badge/dependabot-enabled-025e8c?logo=dependabot)](.github/dependabot.yml)

Self-hosted web app that polls your Google Find Hub trackers and Android phones and forwards every location to your own server. One Docker container. Built on [GoogleFindMyTools](https://github.com/leonboe1/GoogleFindMyTools).

> [!CAUTION]
> Holds Google tokens and live locations. LAN use only, see [Security](#security).

## Quick start

```
docker compose up -d
```

Open `http://localhost:4321` → **Config** → **Sign in with Google**. Source build: `docker compose -f docker-compose.dev.yml up --build`.

## Features

**Devices**
- Cards or sortable table view
- Locate, play / stop sound with ring confirmation
- Last seen, last polled, next poll countdown
- Phone battery, Wi-Fi, SIM and own GPS fix
- Encryption, lost mode and key rotation status
- Per-device locate counters
- Stale-device alerts with repeats

**Map**
- Device list: filter, fly to, hide
- Pin clustering, accuracy circles
- Light, dark, satellite styles
- Plus codes and copyable coordinates
- Right-click to report a tracker's location

**Manage trackers**
- Lost mode with finder contact info
- Rename, rotate keys, delete
- Phones without a canonical ID

**Forwarding**
- Unlimited endpoints per device, own cron each
- Generic HTTP builder with `{{variables}}`
- Presets: Traccar, OwnTracks, PhoneTrack, Home Assistant
- Skip if not moved, already sent, inaccurate or wrong report type
- Normal or Advanced (phone status) request
- Semantic place → fixed coordinates
- Send now, request preview

**Apple Find My**
- Apple ID sign-in with 2FA
- OpenHaystack-style tags
- DIY tags on both Google and Apple
- Reports merged into every locate

**DIY trackers**
- Register ESP32 / Zephyr trackers
- Build and flash ESP32 / C3 firmware in the browser
- Battery level and unwanted-tracking flag
- Background EID upload

**Tools**
- Identify an unknown tracker from its EID
- Add Apple-only tags

**Operations**
- Logs page, Apprise notifications, outage alert
- Account-wide Google rate limit
- Basic Auth, HTTPS, credentials encrypted at rest
- Prometheus `/metrics`, debug export

## Screenshots

| | |
|---|---|
| ![Devices, table view](docs/screenshots/devices-table.png) | ![Devices, card view](docs/screenshots/devices-cards.png) |
| Devices, table view | Devices, card view |
| ![Map](docs/screenshots/map.jpg) | ![Map popup, satellite](docs/screenshots/map-popup.jpg) |
| Map with device list | Satellite style, popup |
| ![Endpoint settings](docs/screenshots/endpoint.png) | ![Config page](docs/screenshots/config.png) |
| Forwarding endpoint and variables | Config |
| ![Tools page](docs/screenshots/tools.png) | ![Firmware builder](docs/screenshots/firmware.png) |
| Tools | Firmware builder |

## Configuration

All optional. Set in `.env` (see `.env.example`) or the compose file. Most app settings live on the Config page instead.

| Variable | Default | |
|---|---|---|
| `HTTP_USER` / `HTTP_PASSWORD` | unset | Basic Auth for the whole UI |
| `APPRISE_URLS` / `APPRISE_NOTIFY_LEVEL` | unset / WARNING | Initial notification targets, editable on the Config page |
| `SECRETS_ENCRYPTION_KEY` | unset | Encrypt credentials at rest. Losing it means signing in again |
| `HTTPS_ENABLED` | unset | `1` for HTTPS with a self-signed cert |
| `TZ` | UTC | Timezone |

<details>
<summary><strong>Advanced</strong></summary>

| Variable | Default | |
|---|---|---|
| `GFMT_DATA_DIR` | `/data` | All persisted state |
| `GFMT_FIRMWARE_DIR` | `/firmware` | ESP-IDF toolchain and builds, kept out of the data volume |
| `GFMT_FIRMWARE_KEEP_BUILDS` | 5 | Firmware builds kept |
| `GFMT_FIRMWARE_BUILD_TTL_S` | 2592000 | Build max age, 0 = no limit |
| `GFMT_ESP_IDF_IDLE_TTL_S` | 2592000 | Remove idle toolchain after, 0 = keep |
| `GFMT_FIRMWARE_BUILD_TIMEOUT_S` / `GFMT_ESP_IDF_PROVISION_TIMEOUT_S` | 900 / 1800 | Firmware build and toolchain install timeouts |
| `GFMT_BROWSER_IDLE_TIMEOUT_S` | 600 | Close the sign-in browser after this long idle |
| `GFMT_BROWSER_DOWNLOAD_TIMEOUT_S` / `GFMT_BROWSER_APT_IDLE_TIMEOUT_S` | 300 / 300 | Sign-in browser install timeouts |
| `DEFAULT_POLL_INTERVAL_S` | 300 | Poll interval for a new device |
| `LOCATE_CONCURRENCY` | 5 | Parallel locates |
| `LOCATE_TIMEOUT_S` | 60 | Locate timeout |
| `STALENESS_SWEEP_INTERVAL_S` | 3600 | Alert check for devices without endpoints |
| `DEVICE_LIST_CACHE_TTL_S` | 86400 | How long Google's device list is cached |
| `FORWARD_LOG_MAX_ENTRIES` / `SYSTEM_LOG_MAX_ENTRIES` | 1000 / 5000 | Log entries kept |
| `EID_UPLOAD` | on | `on`, `dry-run` or `off`. Uploads trackers' rotating IDs so crowdsourced reports keep coming |
| `EID_UPLOAD_INTERVAL_S` | 86400 | Upload interval (min 3600), kept across restarts |
| `EID_UPLOAD_DRIFT_SLOTS` | 2 | Extra ID periods around the calibrated clock |
| `EID_UPLOAD_MAX_DAYS` | 2 | Days of future IDs per upload, keep above the interval |
| `QUERY_THROTTLE_MAX` / `QUERY_THROTTLE_WINDOW_S` / `QUERY_MIN_SPREAD_S` | 20 / 60 / 1 | Google rate limit, also on the Config page |
| `GFMT_TLS_CERT_PATH` / `GFMT_TLS_KEY_PATH` | unset | Your own cert instead of self-signed |
| `GFMT_TLS_SAN` | unset | Extra hostnames/IPs for the self-signed cert |
| `GFMT_TLS_VALIDITY_DAYS` | 825 | Self-signed cert lifetime (Safari caps at 825) |

</details>

<details>
<summary><strong>Prometheus metrics</strong> (<code>/metrics</code>)</summary>

| Metric | Labels |
|---|---|
| `gfmt_uptime_seconds`, `gfmt_logged_in`, `gfmt_apple_signed_in`, `gfmt_build_info` | `sha`, `branch` on build info |
| `gfmt_query_gate_waiting` | |
| `gfmt_devices_configured`, `gfmt_forwarding_endpoints_configured`, `gfmt_stale_devices_total` | |
| `gfmt_forward_log_entries`, `gfmt_system_log_entries` | `status` / `level` |
| `gfmt_eid_upload_last_timestamp_seconds` | |
| `gfmt_device_last_fix_timestamp_seconds`, `gfmt_device_last_fix_accuracy_meters`, `gfmt_device_last_polled_timestamp_seconds` | `device`, `id` |
| `gfmt_device_battery_percent`, `gfmt_device_encryption_ok` | `device`, `id` |
| `gfmt_device_locates_total` / `gfmt_device_reports_total` | `device`, `id`, `result` / `kind` |
| `gfmt_endpoint_last_forward_timestamp_seconds`, `gfmt_endpoint_last_forward_ok` | `device`, `id`, `endpoint` |

</details>

## Security

> [!CAUTION]
> Plain HTTP with no auth by default. Keep it on your LAN or behind a VPN / reverse proxy.

- `HTTP_USER` / `HTTP_PASSWORD` gate everything, `/docs` included.
- `HTTPS_ENABLED=1` encrypts traffic; self-signed is no substitute for a real proxy.
- `SECRETS_ENCRYPTION_KEY` encrypts credentials. Back it up, it isn't stored anywhere.
- Everything worth backing up is in `GFMT_DATA_DIR`. Nothing phones home except Google, Apple (if used) and your Apprise targets.

## Running it as a CLI tool

```
git clone https://github.com/P6g9YHK6/GoogleFindMyToolsWebUi && cd GoogleFindMyToolsWebUi
pip install -r requirements.txt
python main.py
```

Needs an up-to-date Chrome for the first sign-in (`GFMT_CHROME_BINARY` points at a specific one), saved to `Auth/auth.yaml` (copy it to a headless machine to skip Chrome there).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request, [ARCHITECTURE.md](ARCHITECTURE.md) for how the pieces fit, and [SECURITY.md](SECURITY.md) to report a vulnerability privately.

## TODO
- Add a new Bluetooth tracker via browser api
- Esp32 proximity trackers feature

## License

[GPL-3.0](LICENSE), same as upstream [leonboe1/GoogleFindMyTools](https://github.com/leonboe1/GoogleFindMyTools).
