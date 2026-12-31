""""Export debug info" button on the Config page (GitHub issue #23) - a
downloadable snapshot of a fresh device-list query plus a locate attempt for
every device, for attaching to a bug report.

Bundled as a 7z archive via py7zr, built entirely in memory - not zip
(stdlib zipfile can't write encrypted archives, and 7z's AES-256 beats zip's
ZipCrypto anyway). Password optional: blank for a plain local download, set
one to safely attach to a public issue.

Three independent toggles: include_live_query (a fresh device-list+locate
query; off needs no Google sign-in at all), include_logs (last
_LOG_LINES_LIMIT lines of both logs, default off), anonymize_locations
(scrubs decoded coordinates/accuracy/altitude/semantic names to random
values, keeping the JSON's *shape* for debugging without the real location -
the still-encrypted raw_hex.txt/protobuf_text.txt are left out of the
archive entirely instead, see _ANONYMIZATION_NOTICE). At least one of
include_live_query/include_logs must be set.

Always included, even in a logs-only export: the build, which stored
credentials exist and have the expected shape (webui/auth_state.py's
credential_summary(), presence only), the push connection's state (a locate
answer arrives over it, so a dead or contested one times out every locate)
and the sign-in browser's last state. For phones, the live query also asks
the phone itself for its status when the Phones setting is on, since that
request can time out on its own.

SECURITY: this route must never surface an actual account credential - it
only goes through request_device_list()/get_location_data_for_device(),
which pull tokens internally but never return them. Never import
Auth.token_cache/Auth.aas_token_retrieval/Auth.adm_token_retrieval here.
As a last line on top of that, every file goes through _SecretFilter on its
way into the archive: any stored credential found in it (as text or as hex,
the raw protobuf dumps' form) is replaced, whatever put it there.
"""

import asyncio
import io
import json
import platform
import random
import re
import string
import sys
import time

import py7zr
from fastapi import APIRouter, Form
from fastapi.responses import JSONResponse, Response
from google.protobuf import text_format

from Auth.fcm_receiver import FcmReceiver
from NovaApi.ExecuteAction.LocatePhone.phone_status import PHONE_ID_PREFIX, get_phone_status
from NovaApi.ExecuteAction.LocateTracker.decrypt_locations import create_map_links
from NovaApi.ListDevices.nbe_list_devices import request_device_list
from ProtoDecoders.decoder import custom_message_formatter, get_device_details, parse_device_list_protobuf
from webui import (
    browser_provisioning,
    config,
    demo_mode,
    settings_registry,
    settings_store,
    system_log_store,
    update_check,
)
from webui.auth_state import credential_summary, is_logged_in, secret_values
from webui.deps import locate_device_with_capture, run_blocking
from webui.device_list_cache import device_list_cache
from webui.forwarders import config_store
from webui.forwarders import log_store as forward_log_store
from webui.url_redact import redact_urls

router = APIRouter()

# Newest-first cap on each log store pulled into the archive - generous
# enough to cover "what happened around the time the issue occurred" without
# ballooning the download into the store's full multi-thousand-entry cap.
_LOG_LINES_LIMIT = 500

_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# Four decimals is about 10 m, nothing else in a log line looks like that
_COORDINATE_RE = re.compile(r"-?\b\d{1,3}\.\d{4,}\b")
# What stays readable about a device when anonymizing: what kind of thing it
# is, and what a bug report is usually about.
_DEVICE_FIELDS_KEPT = {
    "canonic_id", "name_is_fallback", "last_seen", "is_phone", "is_fast_pair", "device_type", "type_id",
    "manufacturer", "model", "registered_at", "lost_mode", "key_rotation_needed", "is_shared", "ringing_volume",
    "ringing_volume_supported", "components", "supported_actions", "can_sound",
}
_PERSONAL_SETTINGS = {
    "semantic_location_map", "lost_contact_phone_number", "lost_contact_email", "lost_contact_message", "http_user",
    "gfmt_tls_san", "trusted_origins",
}


class _Scrubber:
    """Takes what identifies a person out of free text: device names (always
    the same stand-in for the same device), emails, coordinates, the saved
    contact details and place names."""

    def __init__(self, devices: list[dict]):
        settings = settings_store.load()
        self.names: dict[str, str] = {}
        stored = config_store.all_devices()
        for number, canonic_id in enumerate(dict.fromkeys([*(d["canonic_id"] for d in devices), *stored]), 1):
            saved = stored.get(canonic_id) or {}
            listed: dict = next((d for d in devices if d["canonic_id"] == canonic_id), {})
            for name in (listed.get("name"), saved.get("display_name"), saved.get("google_name")):
                if name and name != canonic_id:
                    self.names.setdefault(name, f"device-{number}")
        for place in settings.get("semantic_location_map") or {}:
            self.names.setdefault(place, "(place)")
        for key in ("lost_contact_phone_number", "lost_contact_email", "lost_contact_message"):
            if settings.get(key):
                self.names.setdefault(settings[key], "(contact)")
        # Longest first, "Bike" must not eat half of "Bike 2"
        ordered = sorted(self.names, key=len, reverse=True)
        self._names_re = re.compile("|".join(rf"(?<!\w){re.escape(n)}(?!\w)" for n in ordered)) if ordered else None

    def text(self, value: str) -> str:
        value = redact_urls(value)
        if self._names_re is not None:
            value = self._names_re.sub(lambda m: self.names[m.group(0)], value)
        return _COORDINATE_RE.sub("(coordinate)", _EMAIL_RE.sub("(email)", value))

    def device(self, details: dict) -> dict:
        kept = {k: (v if k in _DEVICE_FIELDS_KEPT or v in (None, "", [], {}) else "(removed)")
                for k, v in details.items()}
        kept["name"] = self.names.get(details.get("name") or "", details.get("name") and "(removed)")
        return kept

    def payload(self, value: str) -> str:
        """A forwarding log entry's location, still in the same shape."""
        try:
            location = json.loads(value)
        except ValueError:
            return "(removed)" if value else ""
        if not isinstance(location, dict):
            return "(removed)"
        location = _anonymize_location(location)
        return json.dumps(location, default=str)


async def _fetch_device_list_debug() -> dict:
    """Same request/parse/get_device_details sequence
    webui/routers/devices.py's get_devices() uses - deliberately NOT read
    from webui/device_list_cache.py, since this export exists specifically to
    capture a fresh query, not whatever the last page load happened to see."""
    def _fetch():
        result_hex = request_device_list()
        device_list_proto = parse_device_list_protobuf(result_hex)
        text_dump = text_format.MessageToString(device_list_proto, message_formatter=custom_message_formatter)
        details = get_device_details(device_list_proto)
        return {"raw_hex": result_hex, "text_dump": text_dump, "details": details}

    result = await run_blocking(_fetch)
    # The Devices/Settings pages' own short-lived cache (webui/device_list_cache.py)
    # would otherwise keep serving a slightly-older copy for a few more
    # seconds after this fresh pull - invalidate it so they pick this one up
    # on their very next load too.
    device_list_cache.invalidate()
    return result


async def _phone_status(device: dict, name: str) -> dict:
    """The phone's own answer, reduced to what was there: battery, Wi-Fi,
    SIM name and fix as booleans, never their values."""
    capture: dict = {}
    try:
        status = await run_blocking(get_phone_status, device["android_id"], name, config.LOCATE_TIMEOUT_S, capture)
    except Exception as e:
        return {"outcome": "error", "error": str(e)}
    if status is None:
        return {"outcome": "timeout", "push_status": capture.get("push_status")}
    return {
        "outcome": "ok",
        "battery": status.get("battery_pct") is not None,
        "wifi": status.get("wifi_ssid") is not None,
        "sim": status.get("sim_name") is not None,
        "own_fix": status.get("location") is not None,
    }


async def _locate_all(devices: list[dict]) -> dict[str, dict]:
    """Fires locate_device_with_capture() for every device concurrently
    (bounded by the same semaphore every other locate path shares - see
    webui/deps.py). One device's failure/timeout is recorded against just
    that device and never aborts the rest of the export."""
    ask_phones = bool(settings_store.load().get("phone_status", True))

    async def _one(device: dict) -> tuple[str, dict]:
        canonic_id = device["canonic_id"]
        name = device.get("name") or canonic_id
        is_phone = bool(device.get("is_phone") and device.get("android_id"))
        result: dict
        if canonic_id.startswith(PHONE_ID_PREFIX):
            # Google lists this phone without a canonic id, so there is no
            # tracker locate to run, only the phone's own answer.
            result = {"outcome": "skipped: phone without a canonic id", "locations": []}
        else:
            # Passed in rather than only taken from the return value, so the raw
            # response survives a failed decrypt - exactly the case this export
            # is most needed for.
            capture: dict = {}
            try:
                locations, capture = await locate_device_with_capture(
                    canonic_id, name, timeout=config.LOCATE_TIMEOUT_S, capture=capture,
                )
                outcome = "timeout" if capture.get("timed_out") else "ok"
                result = {"outcome": outcome, "locations": locations, **capture}
            except Exception as e:
                result = {"outcome": "error", "error": str(e), **capture}
        if is_phone:
            result["phone_status"] = await _phone_status(device, name) if ask_phones else {"outcome": "off in settings"}
        return canonic_id, result

    if not devices:
        return {}
    results = await asyncio.gather(*(_one(d) for d in devices))
    return dict(results)


def _environment_summary() -> dict:
    """What the bug report would otherwise have to ask for: build, runtime,
    credentials (presence only), the push connection and the sign-in
    browser."""
    receiver = FcmReceiver.existing()
    browser = browser_provisioning.get_state()
    return {
        "build": {
            "sha": config.GFMT_BUILD_SHA, "date": config.GFMT_BUILD_DATE, "branch": config.GFMT_BUILD_BRANCH,
            "update_channel": update_check.channel(),
        },
        "runtime": {"python": sys.version.split()[0], "machine": platform.machine(), "system": platform.system()},
        "credentials": credential_summary(),
        # None until something has needed a push (a locate, a sound, the
        # sign-in) since the last start.
        "push_connection": receiver.status() if receiver else None,
        "sign_in_browser": {
            "phase": browser.get("phase"),
            "message": redact_urls(browser.get("message") or ""),
            "error": redact_urls(browser.get("error") or "") or None,
        },
    }


def _non_secret_settings_summary(anonymize: bool) -> dict:
    """Every setting with where it came from (env / file / default), minus
    secrets and the raw apprise_urls string, which can carry tokens in
    apprise's own non-http URL schemes (discord://, telegram://, ntfy://,
    ...). Anonymized, the personal ones only say whether they're set."""
    summary = {}
    for row in settings_registry.describe():
        setting = row["setting"]
        if setting.secret or setting.key == "apprise_urls" or (anonymize and setting.key in _PERSONAL_SETTINGS):
            summary[setting.key] = {"configured": row["has_value"], "source": row["source"]}
        else:
            summary[setting.key] = {"value": redact_urls(row["value"]) if isinstance(row["value"], str) else row["value"],
                                    "source": row["source"]}
    return summary


def _random_text_like(value: str) -> str:
    """Same length as the original, so the archive still shows roughly what
    kind of thing was there (a short label vs. a full street address)
    without carrying any of the actual characters over."""
    alphabet = string.ascii_letters + string.digits
    return "".join(random.choice(alphabet) for _ in range(max(len(value), 6)))


def _anonymize_location(location: dict) -> dict:
    """Replaces one decrypted location's real coordinates/accuracy/altitude
    with random-but-plausible numbers, and any semantic place name with
    random characters - see this module's docstring for the full rationale.
    status/status_id/is_own_report/is_semantic/time are left alone: they're
    categorical/timing fields needed to debug parsing logic, not GPS data."""
    anon = dict(location)
    if anon.get("latitude") is not None:
        anon["latitude"] = round(random.uniform(-90, 90), 6)
    if anon.get("longitude") is not None:
        anon["longitude"] = round(random.uniform(-180, 180), 6)
    if anon.get("altitude") is not None:
        anon["altitude"] = round(random.uniform(-100, 3000), 2)
    if anon.get("accuracy") is not None:
        anon["accuracy"] = round(random.uniform(1, 500), 1)
    if anon.get("semantic_name"):
        anon["semantic_name"] = _random_text_like(anon["semantic_name"])
    for key in ("wifi_ssid", "sim_name"):
        if anon.get(key):
            anon[key] = "(removed)"
    if anon.get("map_links") and anon.get("latitude") is not None and anon.get("longitude") is not None:
        # Regenerated from the now-scrambled coordinates - the real ones
        # were baked into these URLs by the same create_map_links() call
        # decrypt_location_response_locations() itself uses.
        anon["map_links"] = create_map_links(anon["latitude"], anon["longitude"])
    return anon


_ANONYMIZATION_NOTICE = (
    "This export was anonymized. Coordinates, accuracy and altitude are random numbers, place names random "
    "characters. Device names are replaced by device-1, device-2, ... everywhere, logs included. Emails, contact "
    "details, IMEI, carrier, Wi-Fi and SIM names are removed, and so is what destinations answered.\n\n"
    "The raw dumps (raw_hex.txt and protobuf_text.txt, of the device list and of each locate) are left out: they "
    "hold all of the above and can't be cleaned.\n\n"
    "Re-run the export with Anonymize turned off if the raw dumps are needed."
)


_SECRET_REMOVED = "[removed: account secret]"


class _SecretFilter:
    """Stands in for the archive while it's written: replaces every stored
    credential in each file before it goes in, as plain text and in hex
    (either case), and notes which files had one."""

    def __init__(self, archive, secrets: set[str]):
        self._archive = archive
        self._patterns = []
        for secret in sorted(secrets, key=len, reverse=True):
            self._patterns.append(re.escape(secret))
            self._patterns.append("(?i:" + re.escape(secret.encode("utf-8").hex()) + ")")
        self._regex = re.compile("|".join(self._patterns)) if self._patterns else None
        self.cleaned: list[str] = []

    def writestr(self, data: str, name: str) -> None:
        if self._regex is not None:
            data, count = self._regex.subn(_SECRET_REMOVED, data)
            if count:
                self.cleaned.append(name)
        self._archive.writestr(data, name)


def _build_archive(
    device_list_debug: dict | None, locate_results: dict, include_logs: bool,
    anonymize_locations: bool, password: str,
) -> bytes:
    scrub = _Scrubber(device_list_debug["details"] if device_list_debug else []) if anonymize_locations else None
    manifest = {
        "exported_at": time.strftime("%Y-%m-%d %H:%M:%S %z"),
        "live_query_included": device_list_debug is not None,
        "device_count": len(device_list_debug["details"]) if device_list_debug else 0,
        "locate_outcomes": {cid: r["outcome"] for cid, r in locate_results.items()},
        "logs_included": include_logs,
        "locations_anonymized": anonymize_locations,
        "raw_location_dumps_omitted": anonymize_locations,
        "settings": _non_secret_settings_summary(anonymize_locations),
        **_environment_summary(),
    }

    buf = io.BytesIO()
    with py7zr.SevenZipFile(
        buf, "w", password=password or None,
        # Also hides filenames/archive structure, not just member content -
        # only worth the extra overhead when a password was actually given.
        header_encryption=bool(password),
    ) as raw_archive:
        archive = _SecretFilter(raw_archive, secret_values())
        archive.writestr(json.dumps(manifest, indent=2, default=str), "manifest.json")
        if anonymize_locations:
            # A plain-text callout too, not just a manifest.json field - so
            # the reason locate/<device>/raw_hex.txt is missing is obvious
            # to whoever opens this archive without having to go dig through
            # the manifest first.
            archive.writestr(_ANONYMIZATION_NOTICE, "ANONYMIZATION_NOTICE.txt")

        if device_list_debug is not None:
            details = device_list_debug["details"]
            if scrub is None:
                archive.writestr(device_list_debug["raw_hex"], "device_list/raw_hex.txt")
                archive.writestr(device_list_debug["text_dump"], "device_list/protobuf_text.txt")
            else:
                details = [scrub.device(d) for d in details]
            archive.writestr(json.dumps(details, indent=2, default=str), "device_list/decoded.json")

            for canonic_id, r in locate_results.items():
                base = f"locate/{canonic_id}"
                error = redact_urls(r["error"]) if r.get("error") else None
                if scrub is not None and error:
                    error = scrub.text(error)
                status = {"outcome": r["outcome"], "error": error}
                if r.get("push_status"):
                    status["push_status"] = r["push_status"]
                if r.get("phone_status"):
                    phone = dict(r["phone_status"])
                    if phone.get("error"):
                        phone["error"] = redact_urls(phone["error"])
                        if scrub is not None:
                            phone["error"] = scrub.text(phone["error"])
                    status["phone_status"] = phone
                archive.writestr(json.dumps(status, indent=2), f"{base}/status.json")
                # The raw hex/protobuf text dumps carry the location as
                # still-encrypted E2EE ciphertext, not plaintext coordinates -
                # normally harmless to include. But anonymize_locations
                # promises a scrubbed export, and these two are the one
                # thing that promise can't actually cover, so they're left
                # out entirely rather than included un-scrubbed (see
                # _ANONYMIZATION_NOTICE above).
                if not anonymize_locations:
                    if "raw_hex" in r:
                        archive.writestr(r["raw_hex"], f"{base}/raw_hex.txt")
                    if "device_update_text" in r:
                        archive.writestr(r["device_update_text"], f"{base}/protobuf_text.txt")
                if "locations" in r:
                    locations = r["locations"]
                    if anonymize_locations:
                        locations = [_anonymize_location(loc) for loc in locations]
                    archive.writestr(json.dumps(locations, indent=2, default=str), f"{base}/decoded_locations.json")

        if include_logs:
            system_lines = system_log_store.recent_entries(limit=_LOG_LINES_LIMIT)
            forward_lines = forward_log_store.recent_entries(limit=_LOG_LINES_LIMIT)

            clean = scrub.text if scrub is not None else redact_urls
            system_text = "\n".join(
                f"{e['time']}\t{e['level']}\t{e['logger']}\t{clean(e['message'])}" for e in system_lines
            )
            forward_text = "\n".join("\t".join([
                str(e["time"]), e["canonic_id"], clean(e["device_name"]), e["endpoint_type"], clean(e["target"]),
                clean(e["status"]),
                scrub.payload(e.get("payload", "")) if scrub is not None else redact_urls(e.get("payload", "")),
                # Whatever the destination answered, often the position again
                "(removed)" if scrub is not None and e.get("response") else redact_urls(e.get("response", "")),
            ]) for e in forward_lines)
            archive.writestr(system_text, "logs/system_log.txt")
            archive.writestr(forward_text, "logs/forward_log.txt")

        if archive.cleaned:
            raw_archive.writestr(
                "An account secret was found in these files and replaced with "
                f"{_SECRET_REMOVED!r}. Please report this as a bug (without the archive):\n"
                + "\n".join(archive.cleaned) + "\n",
                "SECRETS_REMOVED.txt",
            )

    return buf.getvalue()


@router.post("/auth/debug-export")
async def debug_export(
    password: str = Form(""),
    include_logs: bool = Form(False),
    # Defaults False, not True, deliberately - FastAPI/pydantic's bool
    # coercion for Form fields treats an empty-string value ("" - what the
    # frontend's JS always sends for an unchecked box, see
    # webui/static/debug_export.js) as "use the field's default" rather than
    # False, but only when that default is True. Keeping every boolean
    # toggle here defaulted to False sidesteps that quirk entirely: "" and
    # "true"/omitted then behave the same, predictable way for all three.
    include_live_query: bool = Form(False),
    anonymize_locations: bool = Form(False),
):
    # POST (not GET/<a download>) specifically so `password` never lands in
    # the URL - query strings end up in browser history and server access
    # logs, a form body doesn't.
    if not include_live_query and not include_logs:
        return JSONResponse({"error": "Select at least one of Live query or Logs to export."}, status_code=400)

    if include_live_query and demo_mode.is_demo_mode():
        # A live query does a real, uncached device-list + locate-all
        # against Google's backend (see _fetch_device_list_debug/_locate_all
        # above) - disabled outright in demo mode rather than faked, same
        # reasoning as Firmware Build (webui/firmware_build.py). A logs-only
        # export (include_live_query off) is unaffected - it only reads the
        # already demo-aware log stores, see webui/forwarders/log_store.py/
        # webui/system_log_store.py.
        return JSONResponse({"error": "Live API query is disabled on this demo instance."}, status_code=400)

    device_list_debug = None
    locate_results: dict = {}
    if include_live_query:
        # Only needed for the live query - a logs-only export needs no
        # Google account at all, so this check is skipped entirely when
        # include_live_query is off.
        if not is_logged_in():
            return JSONResponse({"error": "Not signed in - sign in first."}, status_code=400)

        try:
            device_list_debug = await _fetch_device_list_debug()
        except Exception as e:
            return JSONResponse({"error": f"Device list query failed: {e}"}, status_code=502)

        locate_results = await _locate_all(device_list_debug["details"])

    archive_bytes = _build_archive(device_list_debug, locate_results, include_logs, anonymize_locations, password)
    filename = f"gfmt-debug-export-{time.strftime('%Y%m%d-%H%M%S')}.7z"
    return Response(
        archive_bytes,
        media_type="application/x-7z-compressed",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
