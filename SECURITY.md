# Security policy

## Supported versions

Only the latest release (the `:latest` image) and `main` (the `:dev` image) get fixes. Update before reporting.

## Reporting a vulnerability

Please don't open a public issue. Use **Report a vulnerability** on the [Security tab](https://github.com/P6g9YHK6/GoogleFindMyToolsWebUi/security/advisories/new) instead, so it stays private until a fix is out.

Include the version (bottom of the sidebar, or the image tag), how you run it, and steps to reproduce. I'll reply within a few days.

## Scope

The app holds long-lived Google and Apple account tokens and live locations. It is meant for a trusted LAN or behind a VPN or reverse proxy (see [Security](README.md#security) in the README). Things that matter most:

- Anything that lets someone without access read or take tokens, credentials, keys or locations
- Bypassing `HTTP_USER` and `HTTP_PASSWORD` when both are set
- Decrypting the stored credentials without `SECRETS_ENCRYPTION_KEY` when it is set
- Remote code execution, path traversal or injection through the web UI, its API, forwarding templates or the firmware builder
- Forwarding endpoints: leaking an endpoint's password (MQTT, Basic Auth) into the preview, the logs or a debug export
- MQTT: anything that lets a broker user do more than press the Locate and sound buttons the discovery publishes
- Debug exports: anything personal left in an export with Anonymize locations ticked, or one with a password that opens without it

Out of scope: an attacker who already has shell or file access to the container or host (that is full compromise whatever the app does), the web UI reached over plain HTTP with no auth (the default, warned about in the README and the app), and Google's or Apple's own services.

🐤
