"""Changes to a tracker at Google, from its Manage section on the Devices
page (devices/_sections.html): lost mode and the contact info a finder
sees, renaming, and removing it from the account. Each one re-renders the
devices fragment with a short notice of what happened."""

import logging

from fastapi import APIRouter, Form, Request

from SpotApi.RotateBleDeviceKeys import rotate_ble_device_keys
from SpotApi.UpdateBleDevice import update_ble_device
from SpotApi.UploadOwnerScans import upload_owner_scans
from webui import auth_state, demo_mode, device_store, lost_mode, mqtt_bridge, scheduler
from webui.deps import fetch_device_details, run_blocking
from webui.device_list_cache import device_list_cache
from webui.routers.devices import render_devices_table
from webui.templating import templates

logger = logging.getLogger(__name__)

router = APIRouter()


async def _detail(canonic_id: str) -> dict | None:
    details = await run_blocking(fetch_device_details)
    return next((d for d in details if d["canonic_id"] == canonic_id), None)


async def _run(request: Request, canonic_id: str, action, done: str):
    """Shared shape of every action: gate, look the device up, call Google,
    refresh the cached device list, re-render with a notice."""
    if not auth_state.is_logged_in() and not demo_mode.devices_placeholder_active():
        return templates.TemplateResponse(request, "_not_signed_in.html", {})
    if demo_mode.is_demo_mode():
        return await render_devices_table(request, {"ok": False, "message": "Not available in the demo."})
    try:
        detail = await _detail(canonic_id)
    except Exception as e:
        logger.warning("%s: couldn't read the device list: %s", done, e)
        return await render_devices_table(request, {"ok": False, "message": f"{done}: {e}"})
    if detail is None or detail.get("is_phone"):
        return await render_devices_table(request, {"ok": False, "message": "Only trackers can be changed here."})
    try:
        message = await action(detail) or done
    except Exception as e:
        logger.warning("%s failed for %s: %s", done, detail["name"], e)
        return await render_devices_table(request, {"ok": False, "message": f"{detail['name']}: {e}"})
    device_list_cache.invalidate()
    logger.info("%s: %s", detail["name"], message)
    return await render_devices_table(request, {"ok": True, "message": f"{detail['name']}: {message}"})


@router.post("/devices/{canonic_id}/lost-mode")
async def set_lost_mode(request: Request, canonic_id: str, enabled: str = Form("0")):
    turn_on = enabled == "1"

    async def action(detail):
        await run_blocking(update_ble_device.set_lost_mode, canonic_id, turn_on)
        if turn_on:
            contact = lost_mode.effective_contact(canonic_id)
            if any(contact.values()):
                await run_blocking(
                    update_ble_device.set_contact_info, canonic_id,
                    contact["phone_number"], contact["message"], contact["email"],
                )
        return "lost mode on" if turn_on else "lost mode off"

    return await _run(request, canonic_id, action, "Lost mode")


@router.post("/devices/{canonic_id}/lost-contact")
async def set_lost_contact(request: Request, canonic_id: str, phone_number: str = Form(""),
                           message: str = Form(""), email: str = Form("")):
    async def action(detail):
        lost_mode.set_device_contact_override(
            canonic_id, {"phone_number": phone_number, "message": message, "email": email},
        )
        contact = lost_mode.effective_contact(canonic_id)
        await run_blocking(
            update_ble_device.set_contact_info, canonic_id,
            contact["phone_number"], contact["message"], contact["email"],
        )
        return "contact info saved"

    return await _run(request, canonic_id, action, "Contact info")


@router.post("/devices/{canonic_id}/rename")
async def rename(request: Request, canonic_id: str, name: str = Form("")):
    new_name = name.strip()

    async def action(detail):
        if not new_name:
            raise ValueError("the name can't be empty")
        await run_blocking(
            update_ble_device.set_description, canonic_id, new_name,
            detail.get("type_id") or 0, detail.get("image_url") or "", detail.get("components") or None,
        )
        return f"renamed to {new_name}"

    return await _run(request, canonic_id, action, "Rename")


@router.post("/devices/{canonic_id}/rotate-keys")
async def rotate_keys(request: Request, canonic_id: str):
    async def action(detail):
        await run_blocking(rotate_ble_device_keys.rotate_keys, canonic_id)
        return "keys re-submitted"

    return await _run(request, canonic_id, action, "Key rotation")


@router.post("/devices/{canonic_id}/owner-location")
async def owner_location(canonic_id: str, latitude: float = Form(...), longitude: float = Form(...),
                         accuracy: float = Form(10.0)):
    """From the map's right-click menu: report the tracker at that spot as
    an owner report. JSON, not the devices fragment - the map shows the
    outcome in its own popup."""
    if demo_mode.is_demo_mode():
        return {"ok": False, "message": "Not available in the demo."}
    if not auth_state.is_logged_in():
        return {"ok": False, "message": "Not signed in."}
    try:
        detail = await _detail(canonic_id)
    except Exception as e:
        logger.warning("Owner location: couldn't read the device list: %s", e)
        return {"ok": False, "message": f"Couldn't read the device list: {e}"}
    if detail is None or detail.get("is_phone"):
        return {"ok": False, "message": "Only trackers can be reported."}
    try:
        await run_blocking(upload_owner_scans.upload_owner_location, canonic_id, latitude, longitude,
                           max(1.0, min(accuracy, 10000.0)))
    except Exception as e:
        logger.warning("Owner location upload failed for %s: %s", detail["name"], e)
        return {"ok": False, "message": str(e)}
    logger.info("Reported %s at %.5f, %.5f as an owner report", detail["name"], latitude, longitude)
    return {"ok": True, "message": f"Reported {detail['name']} here. Google shows it on the next locate."}


@router.post("/devices/{canonic_id}/ringing-volume")
async def ringing_volume(request: Request, canonic_id: str, volume: int = Form(0)):
    async def action(detail):
        if volume not in (0, 1, 2, 3):
            raise ValueError("unknown volume")
        await run_blocking(update_ble_device.set_ringing_volume, canonic_id, volume)
        return "ringing volume changed"

    return await _run(request, canonic_id, action, "Ringing volume")


@router.post("/devices/{canonic_id}/delete")
async def delete(request: Request, canonic_id: str, confirm_name: str = Form("")):
    async def action(detail):
        if confirm_name.strip() != detail["name"]:
            raise ValueError("type the device's exact name to confirm")
        await run_blocking(update_ble_device.delete_device, canonic_id)
        # Its local config, last location, counters... and its poll loop.
        device_store.mutate_device(canonic_id, lambda entry: entry.clear())
        scheduler.restart_device(canonic_id)
        mqtt_bridge.sync()
        return "removed from the account"

    return await _run(request, canonic_id, action, "Delete")
