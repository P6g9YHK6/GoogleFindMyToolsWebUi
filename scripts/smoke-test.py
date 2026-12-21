#!/usr/bin/env python3
"""End-to-end check of a running instance started with DEMO_MODE=1: every page,
the main actions on a demo device, metrics and static files, the way a
browser and the HTMX front end call them. With --user and --password it also
checks that Basic Auth guards everything but /health.

    scripts/smoke-test.py http://127.0.0.1:4321 [--user u --password p] [--sha 1234567]

CI runs it against the Docker image (.github/workflows/test.yml). Prints one
line per check, "ok" or "FAIL", and exits non-zero if any failed or it didn't
reach its end. Only the standard library, so it runs anywhere Python does.
"""

import argparse
import base64
import re
import sys
import time
import urllib.error
import urllib.request

DEVICE = "demo-the-decoy-keys"
failures = 0


def check(name, ok, got=None):
    global failures
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f": got {got!r}"), flush=True)
    if not ok:
        failures += 1


def request(base, path, method="GET", auth=None, htmx=False):
    req = urllib.request.Request(base + path, method=method, data=b"" if method == "POST" else None)
    if auth:
        req.add_header("Authorization", "Basic " + base64.b64encode(auth.encode()).decode())
    if htmx:
        req.add_header("HX-Request", "true")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


def wait_for_health(base, seconds):
    end = time.monotonic() + seconds
    last = None
    while time.monotonic() < end:
        try:
            last = request(base, "/health")
            if last[0] == 200:
                return last
        except OSError as e:
            last = (None, str(e))
        time.sleep(1)
    return last


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("base")
    parser.add_argument("--user")
    parser.add_argument("--password")
    parser.add_argument("--sha", help="build commit the sidebar should show")
    parser.add_argument("--wait", type=int, default=120, help="seconds to wait for /health")
    args = parser.parse_args()
    base = args.base.rstrip("/")
    auth = f"{args.user}:{args.password}" if args.user else None

    status, body = wait_for_health(base, args.wait) or (None, "")
    check("it starts and /health says it's fine", status == 200, (status, body[:200]))
    if status != 200:
        return

    if auth:
        status, _ = request(base, "/")
        check("pages ask for a password", status == 401, status)
        status, _ = request(base, "/", auth=f"{args.user}:wrong")
        check("a wrong password is refused", status == 401, status)
        status, _ = request(base, "/metrics")
        check("metrics ask for a password too", status == 401, status)
        status, _ = request(base, "/health")
        check("/health stays open for Docker's own check", status == 200, status)

    pages = {"/": "Devices", "/settings": "Forwarding Settings", "/tools": "Tools",
             "/firmware": "Firmware", "/auth": "Config", "/logs": "Logs"}
    for path, title in pages.items():
        status, body = request(base, path, auth=auth)
        check(f"{title} opens", status == 200 and f"<title>{title} - " in body, (status, body[:120]))
    home = request(base, "/", auth=auth)[1]
    check("no traceback or server error in the pages", "Traceback" not in home)
    if args.sha:
        check("the sidebar shows the build", args.sha[:7] in home, re.findall(r"[0-9a-f]{7}", home)[:3])

    status, body = request(base, "/devices/table", auth=auth)
    devices = set(re.findall(r'data-canonic-id="([^"]+)"', body))
    check("the demo devices are listed", status == 200 and DEVICE in devices and len(devices) >= 5, (status, sorted(devices)))
    status, body = request(base, f"/settings/devices/{DEVICE}", auth=auth)
    check("a device's forwarding settings open", status == 200, status)

    status, body = request(base, f"/devices/{DEVICE}/locate", "POST", auth=auth, htmx=True)
    check("locating a device gives a location", status == 200 and re.search(r"-?\d+\.\d{3,}, -?\d+\.\d{3,}", body),
          (status, body[:200]))
    for action in ("start", "stop"):
        status, body = request(base, f"/devices/{DEVICE}/sound/{action}", "POST", auth=auth, htmx=True)
        check(f"sound {action} is accepted", status == 200 and "action-status--ok" in body, (status, body[:200]))
    status, body = request(base, "/devices/refresh", "POST", auth=auth, htmx=True)
    check("refreshing the list keeps the devices", status == 200 and DEVICE in body, status)

    status, body = request(base, "/logs/table", auth=auth)
    check("the logs table loads", status == 200, status)
    status, body = request(base, "/metrics", auth=auth)
    check("Prometheus metrics are served", status == 200 and "gfmt_uptime_seconds" in body and "gfmt_build_info" in body,
          (status, body[:200]))
    status, _ = request(base, "/docs", auth=auth)
    check("the API docs open", status == 200, status)

    for asset in dict.fromkeys(re.findall(r'(?:href|src)="(/static/[^"?#]+)', home)):
        status, _ = request(base, asset, auth=auth)
        check(f"{asset} is served", status == 200, status)
    status, _ = request(base, "/no-such-page", auth=auth)
    check("an unknown page is a 404", status == 404, status)
    print("ok   the test ran to its end")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001 - any crash is a failed run, reported like a check
        check("the test ran to its end", False, repr(e))
    print(f"{failures} check(s) failed" if failures else "All checks passed")
    sys.exit(1 if failures else 0)
