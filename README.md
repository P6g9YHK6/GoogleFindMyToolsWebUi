<p align="center">
  <img src="webui/static/logo.svg" alt="GoogleFindMyToolsWebUi logo" width="160">
</p>

# GoogleFindMyToolsWebUi

[![Lint and test](https://github.com/P6g9YHK6/GoogleFindMyToolsWebUi/actions/workflows/test.yml/badge.svg)](https://github.com/P6g9YHK6/GoogleFindMyToolsWebUi/actions/workflows/test.yml)
[![Docker](https://github.com/P6g9YHK6/GoogleFindMyToolsWebUi/actions/workflows/docker-publish.yml/badge.svg)](https://github.com/P6g9YHK6/GoogleFindMyToolsWebUi/actions/workflows/docker-publish.yml)
[![Firmware build](https://github.com/P6g9YHK6/GoogleFindMyToolsWebUi/actions/workflows/build-firmware-zephyr.yml/badge.svg)](https://github.com/P6g9YHK6/GoogleFindMyToolsWebUi/actions/workflows/build-firmware-zephyr.yml)
[![License](https://img.shields.io/github/license/P6g9YHK6/GoogleFindMyToolsWebUi)](LICENSE)
[![Release](https://img.shields.io/github/v/release/P6g9YHK6/GoogleFindMyToolsWebUi)](https://github.com/P6g9YHK6/GoogleFindMyToolsWebUi/releases)
[![GHCR](https://img.shields.io/badge/ghcr.io-googlefindmytools-blue?logo=docker)](https://github.com/users/P6g9YHK6/packages/container/package/googlefindmytools)
[![Pulls](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fgithub.com%2Fipitio%2Fbackage%2Fraw%2Findex%2FP6g9YHK6%2FGoogleFindMyToolsWebUi%2Fgooglefindmytools.json&query=%24.downloads&logo=docker&label=pulls)](https://github.com/users/P6g9YHK6/packages/container/package/googlefindmytools)

*Find my keys, find my phone, find them all from my own home.*

Self-hosted web app that polls your Google Find Hub trackers and Android phones and forwards every location to your own server. One Docker container. Built on [GoogleFindMyTools](https://github.com/leonboe1/GoogleFindMyTools).

**[See it on the website](https://p6g9yhk6.github.io/GoogleFindMyToolsWebUi/)**, or **[try the demo](https://p6g9yhk6.github.io/GoogleFindMyToolsWebUi/demo/)** in your browser

<p align="center">
  <img src="graphics/hero.png" alt="The Devices page in a browser, with a card per tracker and phone, and the same page on a phone" />
</p>

> [!CAUTION]
> Holds Google tokens and live locations. LAN use only, see [Security](#security).

---

## Quick start

1. Start it: `docker compose up -d` with this repository's [docker-compose.yml](docker-compose.yml), or the Unraid template
2. Open `http://localhost:4321`, go to **Config** and choose **Sign in with Google**
3. Your devices appear on **Devices**. Add an endpoint to one under **Forwarding Settings** to send its locations to your server

To build from source instead: `docker compose -f docker-compose.dev.yml up --build`.

Image tags: `:latest` is the newest [release](https://github.com/P6g9YHK6/GoogleFindMyToolsWebUi/releases), `:1` or `:1.2` stay on that major or minor version, `:1.2.3` is pinned, `:dev` is the latest commit on `main` that passed the tests. Changes are listed in [CHANGELOG.md](CHANGELOG.md).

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
- HTTP or MQTT endpoints, both templated with `{{variables}}`
- Presets: Traccar, OwnTracks, PhoneTrack, Home Assistant (OwnTracks or MQTT discovery)
- Home Assistant over MQTT: tracker, sensors, Locate / Play / Stop buttons, availability, Google account status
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
| ![The Devices page as a table: name, status, location, last seen and next poll for each device](docs/screenshots/devices-table.png) | ![The Devices page as cards, with locate and sound buttons on each](docs/screenshots/devices-cards.png) |
| Devices, table view | Devices, card view |
| ![The map with a pin per device and the device list beside it](docs/screenshots/map.jpg) | ![The map on satellite tiles with one device's popup open](docs/screenshots/map-popup.jpg) |
| Map with device list | Satellite style, popup |
| ![A device's forwarding endpoint: URL template, preview and the variables it can use](docs/screenshots/endpoint.png) | ![The Config page's Google and Apple account cards](docs/screenshots/config.png) |
| Forwarding endpoint and variables | Config |
| ![The Tools page: identify a tracker from its EID, add an Apple Find My tag](docs/screenshots/tools.png) | ![The firmware builder for ESP32 and Zephyr trackers](docs/screenshots/firmware.png) |
| Tools | Firmware builder |

All pictures are real captures of the app in demo mode (`DEMO_MODE=1`). When a push to `main` changes how it looks, CI takes new ones and commits them, and every release gets fresh ones on the website. To make them yourself, with the app running in demo mode on port 4321:

```bash
npm ci && npm run build
node scripts/media/capture.mjs      # writes build/media/raw
node scripts/media/compose.mjs      # writes build/media/repo and build/site
node scripts/media/demo.mjs         # saves the web UI as the website's demo, in build/site/demo
```

## Configuration

Every setting is an **environment variable** or a **config.yaml key** (in the data dir, edited on the Config page). **The environment variable always wins** (an empty one counts as unset); the Config page shows those fields locked. "Live" settings apply on save, "restart" ones after a container restart. `docker-compose.yml` and `.env.example` list every variable, commented out.

| Env only (needed before config.yaml is read) | Default | |
|---|---|---|
| `GFMT_DATA_DIR` | `/data` | All persisted state, config.yaml included |
| `SECRETS_ENCRYPTION_KEY` | unset | Encrypt credentials at rest. Losing it means signing in again |
| `TZ` | UTC | Timezone |

<details>
<summary><strong>All settings</strong></summary>

| Env var | config.yaml key | Default | Applies |
|---|---|---|---|
| `QUERY_THROTTLE_MAX` | `query_throttle_max` | 20 | live |
| `QUERY_THROTTLE_WINDOW_S` | `query_throttle_window_s` | 60 | live |
| `QUERY_MIN_SPREAD_S` | `query_min_spread_s` | 1 | live |
| `APPRISE_URLS` | `apprise_urls` | unset | live |
| `APPRISE_NOTIFY_LEVEL` | `apprise_notify_level` | WARNING | live |
| `GENERAL_OUTAGE_HOURS` | `general_outage_hours` | 0 | live |
| `PHONE_STATUS` | `phone_status` | on | live |
| `LOST_CONTACT_PHONE_NUMBER` | `lost_contact_phone_number` | unset | live |
| `LOST_CONTACT_EMAIL` | `lost_contact_email` | unset | live |
| `LOST_CONTACT_MESSAGE` | `lost_contact_message` | unset | live |
| `APPLE_ANISETTE_URL` | `apple_anisette_url` | unset | live |
| `SEMANTIC_LOCATION_MAP` | `semantic_location_map` | empty | live |
| `DEFAULT_POLL_INTERVAL_S` | `default_poll_interval_s` | 300 | restart |
| `LOCATE_CONCURRENCY` | `locate_concurrency` | 5 | restart |
| `LOCATE_TIMEOUT_S` | `locate_timeout_s` | 60 | restart |
| `DEVICE_LIST_CACHE_TTL_S` | `device_list_cache_ttl_s` | 86400 | restart |
| `STALENESS_SWEEP_INTERVAL_S` | `staleness_sweep_interval_s` | 3600 | restart |
| `EID_UPLOAD` | `eid_upload` | on | restart |
| `EID_UPLOAD_INTERVAL_S` | `eid_upload_interval_s` | 86400 | restart |
| `EID_UPLOAD_DRIFT_SLOTS` | `eid_upload_drift_slots` | 2 | restart |
| `EID_UPLOAD_MAX_DAYS` | `eid_upload_max_days` | 2 | restart |
| `UPDATE_CHECK` | `update_check` | on | restart |
| `HTTP_USER` | `http_user` | unset | restart |
| `HTTP_PASSWORD` | `http_password` | unset | restart |
| `HTTPS_ENABLED` | `https_enabled` | off | restart |
| `GFMT_TLS_CERT_PATH` | `gfmt_tls_cert_path` | unset | restart |
| `GFMT_TLS_KEY_PATH` | `gfmt_tls_key_path` | unset | restart |
| `TRUSTED_ORIGINS` | `trusted_origins` | unset | restart |
| `GFMT_TLS_SAN` | `gfmt_tls_san` | unset | restart |
| `GFMT_TLS_VALIDITY_DAYS` | `gfmt_tls_validity_days` | 825 | restart |
| `FORWARD_LOG_MAX_ENTRIES` | `forward_log_max_entries` | 1000 | restart |
| `SYSTEM_LOG_MAX_ENTRIES` | `system_log_max_entries` | 5000 | restart |
| `GFMT_FIRMWARE_DIR` | `gfmt_firmware_dir` | unset | restart |
| `GFMT_FIRMWARE_KEEP_BUILDS` | `gfmt_firmware_keep_builds` | 5 | restart |
| `GFMT_FIRMWARE_BUILD_TTL_S` | `gfmt_firmware_build_ttl_s` | 2592000 | restart |
| `GFMT_FIRMWARE_BUILD_TIMEOUT_S` | `gfmt_firmware_build_timeout_s` | 900 | restart |
| `GFMT_ESP_IDF_IDLE_TTL_S` | `gfmt_esp_idf_idle_ttl_s` | 2592000 | restart |
| `GFMT_ESP_IDF_PROVISION_TIMEOUT_S` | `gfmt_esp_idf_provision_timeout_s` | 1800 | restart |
| `GFMT_BROWSER_IDLE_TIMEOUT_S` | `gfmt_browser_idle_timeout_s` | 600 | restart |
| `GFMT_BROWSER_DOWNLOAD_TIMEOUT_S` | `gfmt_browser_download_timeout_s` | 300 | restart |
| `GFMT_BROWSER_APT_IDLE_TIMEOUT_S` | `gfmt_browser_apt_idle_timeout_s` | 300 | restart |

`SEMANTIC_LOCATION_MAP` as an env var takes JSON, e.g. `{"Home": {"latitude": 47.1, "longitude": 8.5, "altitude": 400}}`.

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

<details>
<summary><strong>MQTT and Home Assistant</strong></summary>

Set an endpoint's **Type** to MQTT. Its URL is the broker and the topic: `mqtt://user:password@host:1883/gfmt/{{tracker_id}}/location`, or `mqtts://` (port 8883) for TLS. Percent-encode an `@` or `:` in the password. The payload is the endpoint's body (JSON or raw). Options: QoS (default 1), retain (default on), client ID, skip TLS certificate check. The password never shows in the preview, the logs or a debug export.

The **Home Assistant (MQTT discovery)** preset turns **Home Assistant discovery** on (needs Home Assistant 2024.11+ with its MQTT integration on the same broker). Each tracker then appears as a device with:

- a device tracker (home / zones from the fix), and Last seen, Location status (fresh / stale), Accuracy, Report kind, Own report sensors, plus Battery for phones
- Locate now, Play sound and Stop sound buttons, on `gfmt/<id>/locate_now`, `gfmt/<id>/play_sound`, `gfmt/<id>/stop_sound`

They hang under a **Google Find My Tools** device with a Status sensor (`gfmt/status`, flipped to `offline` by the broker if the app goes away, which also makes every tracker unavailable) and a Google account sensor (`gfmt/account`: `ok`, `needs_sign_in` or `needs_e2ee_confirmation`). Discovery is retained; removing the endpoint removes the device from Home Assistant.

Anyone allowed to publish to `gfmt/#` on the broker can press those buttons, so give the broker users an ACL. Going back to an older image keeps MQTT endpoints in the config but sends them as HTTP, which fails and is logged.

</details>

## Security

> [!CAUTION]
> Plain HTTP with no auth by default. Keep it on your LAN or behind a VPN / reverse proxy.

- `HTTP_USER` / `HTTP_PASSWORD` gate everything, `/docs` included.
- `HTTPS_ENABLED=1` encrypts traffic; self-signed is no substitute for a real proxy.
- `SECRETS_ENCRYPTION_KEY` encrypts credentials. Back it up, it isn't stored anywhere.
- Changes and live connections coming from another website open in the same browser are refused. If saving answers "Refused" behind a reverse proxy, the proxy replaces the host name: set `TRUSTED_ORIGINS` to the name in the address bar, e.g. `gfmt.example.com` (comma-separated for several). Not needed otherwise.
- Everything worth backing up is in `GFMT_DATA_DIR`.

There is no telemetry. These are the only outside connections:

| Who | What for | When |
|---|---|---|
| Google | Sign-in, device list, locations, sounds, EID upload | Once an account is set up |
| GitHub | Update check | Every 6 hours, `UPDATE_CHECK=0` turns it off |
| Forwarding endpoints | Locations | Once one is set up |
| Apprise targets | Notifications | If `APPRISE_URLS` is set |
| Apple | Sign-in, Find My reports | If an Apple account is used |
| `anisette.dl.mikealmel.ooo` | Library files for the Apple sign-in | First Apple sign-in, not with `APPLE_ANISETTE_URL`, which is contacted instead |
| Debian and Google downloads | The browser for the Google sign-in | When it gets installed |
| GitHub, Espressif, PyPI | ESP-IDF toolchain | First ESP32 build |
| OpenStreetMap, Esri (satellite style) | Map tiles, loaded by the browser showing the page | When the map is open |
| Hosts of the device pictures | Pictures, loaded by the same browser | On the Devices page |
| unpkg.com | esptool-js, loaded by the same browser | When flashing over USB |

## Good to know

- Keep it on your network or behind a VPN or reverse proxy: it holds account tokens and live locations
- The first Google sign-in runs in the page, in a browser inside the container. On the CLI it needs an up-to-date Chrome
- Requests to Google are throttled for the whole account (20 a minute by default, `QUERY_THROTTLE_*`), so many devices on short schedules wait their turn
- With MQTT, anyone who can publish to `gfmt/#` can press the Locate and Play sound buttons: give the broker users an ACL
- Back up the data directory, and `SECRETS_ENCRYPTION_KEY` if you set it: without the key, you sign in again

## Running it as a CLI tool

```
git clone https://github.com/P6g9YHK6/GoogleFindMyToolsWebUi && cd GoogleFindMyToolsWebUi
pip install -r requirements.txt
python main.py
```

Needs an up-to-date Chrome for the first sign-in (`GFMT_CHROME_BINARY` points at a specific one), saved to `Auth/auth.yaml` (copy it to a headless machine to skip Chrome there).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request, [ARCHITECTURE.md](ARCHITECTURE.md) for how the pieces fit, and [SECURITY.md](SECURITY.md) to report a vulnerability privately. There is also a [code of conduct](CODE_OF_CONDUCT.md), and [ACCESSIBILITY.md](ACCESSIBILITY.md) says how the web UI and the website work for people with disabilities.

## To do

- Add a new Bluetooth tracker via browser api
- Esp32 proximity trackers feature
- Share a tracker with another Google account
- Real battery measurement in the ESP32 firmware
- Zephyr firmware: battery level and Apple Find My

## License

[GPL-3.0](LICENSE), same as upstream [leonboe1/GoogleFindMyTools](https://github.com/leonboe1/GoogleFindMyTools).

<p align="center"><i>Find my keys, find my phone, and the other sock? Still unknown.</i></p>
