"""Tools page: one-off lookups that aren't about a device on this account.

EID lookup asks Google what tracker an advertised EID belongs to - the same
lookup Android's unknown tracker alerts use - so a tracker found nearby can
be identified (manufacturer, model, how to disable it).

Key check decrypts one of your trackers' identity key from a fresh device
list and checks the keys Google stores with it (SpotApi/key_check.py), for
a tracker that's heard but never located."""

import logging
import re

from fastapi import APIRouter, Form, Request

from NovaApi.ListDevices.nbe_list_devices import request_device_list
from ProtoDecoders.decoder import parse_device_list_protobuf
from SpotApi.key_check import check_tracker_keys
from SpotApi.UpdateBleDevice.update_ble_device import TRUNCATED_EID_BYTES, get_scanned_device_info
from webui import demo_data, demo_mode, firmware_store
from webui.auth_state import login_required
from webui.deps import fetch_device_details, run_blocking
from webui.templating import templates

logger = logging.getLogger("webui.tools")

router = APIRouter()

# FMDN service data: frame type 0x40 (normal) or 0x41 (unwanted tracking
# mode), then the 20- or 32-byte EID, then an optional hashed flags byte.
_FMDN_FRAME_TYPES = (0x40, 0x41)


def parse_eid(text: str) -> bytes:
    """The EID out of what someone pasted: the bare EID in hex, or the whole
    FMDN service data (optionally with the 0xFEAA service UUID in front)."""
    cleaned = re.sub(r"(0x|[\s:,-])", "", text.strip(), flags=re.IGNORECASE)
    if not cleaned or not re.fullmatch(r"[0-9a-fA-F]+", cleaned) or len(cleaned) % 2:
        raise ValueError("Paste the EID or the FMDN service data as hex.")
    data = bytes.fromhex(cleaned)
    if data[:2] == b"\xaa\xfe":  # little-endian 0xFEAA service UUID
        data = data[2:]
    if data and data[0] in _FMDN_FRAME_TYPES and len(data) in (21, 22, 33, 34):
        data = data[1:21] if len(data) in (21, 22) else data[1:33]
    if len(data) < TRUNCATED_EID_BYTES:
        raise ValueError(f"That's {len(data)} bytes, an EID has at least {TRUNCATED_EID_BYTES}.")
    return data


@router.get("/tools")
@login_required
async def tools_page(request: Request):
    return templates.TemplateResponse(request, "tools/page.html", {})


@router.get("/tools/key-check/form")
@login_required
async def key_check_form(request: Request):
    """Loaded after the page itself, so the page never waits on Google."""
    return templates.TemplateResponse(request, "tools/_key_form.html", {"trackers": await _key_check_trackers()})


async def _key_check_trackers() -> list[dict] | None:
    """Google trackers with keys in the device list, for the key check's
    picker: no phones, Apple-only tags or Fast Pair entries. None when the
    list couldn't be loaded."""
    try:
        details = (demo_data.demo_device_details() if demo_mode.is_demo_mode()
                   else await run_blocking(fetch_device_details))
    except Exception:  # noqa: BLE001 - the page still works without the picker
        logger.warning("Couldn't load the device list for the key check", exc_info=True)
        return None
    return sorted(
        ({"canonic_id": d["canonic_id"], "name": d["name"]} for d in details
         if not d.get("is_phone") and not d.get("is_fast_pair") and "google" in (d.get("networks") or ["google"])),
        key=lambda d: d["name"].lower(),
    )


def _firmware_builds_for(static_eid: str | None) -> list[dict]:
    """Registrations made here that advertise this key's EID."""
    if not static_eid:
        return []
    return [e for e in firmware_store.list_registered() if (e.get("eid_hex") or "").lower() == static_eid]


@router.post("/tools/key-check")
@login_required
async def key_check(request: Request, canonic_id: str = Form("")):
    context: dict = {}
    if demo_mode.is_demo_mode():
        context["error"] = "Not available in the demo."
    elif not canonic_id:
        context["error"] = "Pick a tracker."
    else:
        try:
            # Fresh, not the shared cache: the point is what Google holds now.
            device_list = parse_device_list_protobuf(await run_blocking(request_device_list))
            report = await run_blocking(check_tracker_keys, device_list, canonic_id)
            report["firmware_builds"] = _firmware_builds_for(report.get("static_eid"))
            context["report"] = report
        except Exception as e:  # noqa: BLE001 - shown to the user, not raised
            logger.exception("Key check failed for %s", canonic_id)
            context["error"] = f"The check didn't finish: {e}"
    return templates.TemplateResponse(request, "tools/_key_result.html", context)


@router.post("/tools/eid-lookup")
@login_required
async def eid_lookup(request: Request, eid: str = Form("")):
    context: dict = {"query": eid}
    if demo_mode.is_demo_mode():
        context["error"] = "Not available in the demo."
    else:
        try:
            context["result"] = await run_blocking(get_scanned_device_info, parse_eid(eid))
            context["searched"] = True
        except ValueError as e:
            context["error"] = str(e)
        except Exception as e:  # noqa: BLE001 - shown to the user, not raised
            context["error"] = f"Google didn't answer the lookup: {e}"
    return templates.TemplateResponse(request, "tools/_eid_result.html", context)
