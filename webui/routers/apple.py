"""Apple Find My: the account sign-in on the Config page (with its 2FA
step), and attaching Apple keys to tags - see webui/apple_findmy.py."""

import logging

from fastapi import APIRouter, Form, Request

from webui import apple_findmy, demo_mode
from webui.auth_state import login_required
from webui.device_list_cache import device_list_cache
from webui.routers.devices import render_devices_table
from webui.templating import templates

logger = logging.getLogger(__name__)

router = APIRouter()


async def _account_fragment(request: Request, error: str | None = None, notice: str | None = None):
    status = {"state": "demo"} if demo_mode.is_demo_mode() else await apple_findmy.status()
    return templates.TemplateResponse(request, "apple/_account.html", {
        "apple": status, "error": error, "notice": notice,
    })


@router.get("/apple/account")
async def account(request: Request):
    return await _account_fragment(request)


@router.post("/apple/sign-in")
async def sign_in(request: Request, apple_id: str = Form(""), password: str = Form("")):
    if demo_mode.is_demo_mode():
        return await _account_fragment(request)
    try:
        await apple_findmy.sign_in(apple_id.strip(), password)
    except Exception as e:
        logger.warning("Apple sign-in failed: %s", e)
        return await _account_fragment(request, error=f"Sign-in failed: {e}")
    return await _account_fragment(request)


@router.post("/apple/2fa/request")
async def request_code(request: Request, method: int = Form(0)):
    try:
        await apple_findmy.request_code(method)
    except Exception as e:
        return await _account_fragment(request, error=str(e))
    return await _account_fragment(request, notice="Code sent - enter it below.")


@router.post("/apple/2fa/submit")
async def submit_code(request: Request, method: int = Form(0), code: str = Form("")):
    try:
        await apple_findmy.submit_code(method, code)
    except Exception as e:
        return await _account_fragment(request, error=str(e))
    return await _account_fragment(request)


@router.post("/apple/sign-out")
async def sign_out(request: Request):
    await apple_findmy.sign_out()
    return await _account_fragment(request)


@router.post("/devices/{device_id}/apple-key")
@login_required
async def link_key(request: Request, device_id: str, private_key: str = Form("")):
    try:
        apple_findmy.set_key(device_id, private_key)
    except Exception as e:  # noqa: BLE001 - anything FindMy.py can't read as a key
        return await render_devices_table(request, {"ok": False, "message": f"Not a valid Apple key: {e}"})
    return await render_devices_table(request, {"ok": True, "message": "Apple Find My key linked"})


@router.post("/devices/{device_id}/apple-key/remove")
@login_required
async def unlink_key(request: Request, device_id: str):
    apple_findmy.remove_key(device_id)
    device_list_cache.invalidate()
    return await render_devices_table(request, {"ok": True, "message": "Apple Find My key removed"})


@router.post("/devices/{device_id}/apple-key/link-registration")
@login_required
async def link_registration(request: Request, device_id: str, eid_hex: str = Form("")):
    try:
        apple_findmy.link_pending(eid_hex, device_id)
    except Exception as e:  # noqa: BLE001
        return await render_devices_table(request, {"ok": False, "message": str(e)})
    return await render_devices_table(request, {"ok": True, "message": "Apple Find My key linked from the registration"})


@router.post("/tools/apple-tag")
@login_required
async def add_apple_tag(request: Request, name: str = Form(""), private_key: str = Form("")):
    if demo_mode.is_demo_mode():
        return templates.TemplateResponse(request, "apple/_added.html", {"error": "Not available in the demo."})
    try:
        device_id = apple_findmy.add_apple_only_tag(name, private_key)
    except Exception as e:  # noqa: BLE001
        return templates.TemplateResponse(request, "apple/_added.html", {"error": f"Not a valid Apple key: {e}"})
    return templates.TemplateResponse(request, "apple/_added.html", {"name": name or "Apple tag", "device_id": device_id})
