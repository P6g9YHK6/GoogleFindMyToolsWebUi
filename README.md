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
- Demo mode

## Screenshots
<img width="1867" height="942" alt="image" src="https://github.com/user-attachments/assets/2097fb72-b9d9-4cf1-8b3e-1d5c85042b9d" />
<img width="1900" height="863" alt="image" src="https://github.com/user-attachments/assets/5ca7601c-cfd2-46ff-b4cd-dc261c04bcc3" />
<img width="1644" height="1280" alt="image" src="https://github.com/user-attachments/assets/f26fd1b3-a7bf-4c5b-8343-631a69918299" />
<img width="982" height="784" alt="image" src="https://github.com/user-attachments/assets/5c609a37-4d6c-4243-9736-56bb720f22d7" />




## Configuration

All optional. Set in `.env` (see `.env.example`) or the compose file. Most app settings live on the Config page instead.

| Variable | Default | |
|---|---|---|
| `HTTP_USER` / `HTTP_PASSWORD` | unset | Basic Auth for the whole UI |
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
| `DEFAULT_POLL_INTERVAL_S` | 300 | Poll interval for a new device |
| `LOCATE_CONCURRENCY` | 5 | Parallel locates |
| `LOCATE_TIMEOUT_S` | 60 | Locate timeout |
| `STALENESS_SWEEP_INTERVAL_S` | 3600 | Alert check for devices without endpoints |
| `EID_UPLOAD` | on | `on`, `dry-run` or `off`. Uploads trackers' rotating IDs so crowdsourced reports keep coming |
| `EID_UPLOAD_INTERVAL_S` | 86400 | Upload interval (min 3600), kept across restarts |
| `EID_UPLOAD_DRIFT_SLOTS` | 2 | Extra ID periods around the calibrated clock |
| `EID_UPLOAD_MAX_DAYS` | 2 | Days of future IDs per upload, keep above the interval |
| `QUERY_THROTTLE_MAX` / `_WINDOW_S` / `QUERY_MIN_SPREAD_S` | 20 / 60 / 1 | Google rate limit, also on the Config page |
| `GFMT_TLS_CERT_PATH` / `GFMT_TLS_KEY_PATH` | unset | Your own cert instead of self-signed |
| `GFMT_TLS_SAN` | unset | Extra hostnames/IPs for the self-signed cert |
| `GFMT_TLS_VALIDITY_DAYS` | 825 | Self-signed cert lifetime (Safari caps at 825) |
| `DEMO_MODE` | unset | `1` for fake data and no outbound calls |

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

Needs an up-to-date Chrome for the first sign-in, saved to `Auth/auth.yaml` (copy it to a headless machine to skip Chrome there).

## TODO
- Add a new Bluetooth tracker via browser api
- Esp32 proximity trackers feature
