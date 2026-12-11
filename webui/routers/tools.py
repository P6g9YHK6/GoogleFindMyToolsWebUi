"""Tools page: one-off lookups that aren't about a device on this account.

EID lookup asks Google what tracker an advertised EID belongs to - the same
lookup Android's unknown tracker alerts use - so a tracker found nearby can
be identified (manufacturer, model, how to disable it)."""

import re

from fastapi import APIRouter, Form, Request

from SpotApi.UpdateBleDevice.update_ble_device import TRUNCATED_EID_BYTES, get_scanned_device_info
from webui import demo_mode
from webui.auth_state import login_required
from webui.deps import run_blocking
from webui.templating import templates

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
