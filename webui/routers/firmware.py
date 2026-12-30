import logging
from datetime import datetime

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import FileResponse

from webui import (
    demo_mode,
    firmware_build,
    firmware_store,
    flash_presets,
    identity_validation,
    registration_presets,
    tracked_registrations,
)
from webui.auth_state import login_required
from webui.firmware_build import REPO_ROOT
from webui.routers.devices import device_type_plain_label, get_devices
from webui.templating import templates

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/firmware")
async def firmware_page(request: Request):
    registered = [
        {**entry, "pair_date_str": datetime.fromtimestamp(entry["pair_date"]).strftime("%Y-%m-%d %H:%M:%S")}
        for entry in firmware_store.list_registered()
    ]
    # Lets firmware.js pre-fill the Advanced section when a known EID is
    # picked/typed, instead of resetting to defaults every time.
    build_settings_by_eid = {
        entry["eid_hex"]: {
            "device_name": entry["device_name"], "adv_interval_ms": entry["adv_interval_ms"],
            "tx_power_dbm": entry["tx_power_dbm"], "tracking_protection": entry["tracking_protection"],
        }
        for entry in registered
    }
    # Pre-fills the Register form's identity section with whatever was last
    # submitted (see firmware_store.py's last_identity record), and supplies
    # the device-type dropdown's options - human-readable labels reused from
    # webui/routers/devices.py rather than duplicating them here.
    device_type_choices = [
        (name, device_type_plain_label(name, is_phone=False))
        for name in identity_validation.DEVICE_TYPE_CHOICES
    ]
    return templates.TemplateResponse(request, "firmware/page.html", {
        "registered": registered,
        "build_settings_by_eid": build_settings_by_eid,
        "state": firmware_build.get_state(),
        "last_identity": firmware_store.load_last_identity(),
        "device_type_choices": device_type_choices,
        "identity_presets": registration_presets.PRESETS,
        "flash_presets": flash_presets.PRESETS,
    })


@router.post("/firmware/build/start")
async def firmware_build_start(
    board: str = Form(...), eid_hex: str = Form(...),
    device_name: str = Form("GFMT Tracker"), adv_interval_ms: int = Form(20),
    tx_power_dbm: int = Form(9), tracking_protection: str = Form("1"),
    battery_level: int = Form(1),
):
    eid_hex = eid_hex.strip()
    device_name = device_name.strip()
    protection = tracking_protection == "1"
    if demo_mode.is_demo_mode():
        # Router-level guard, on top of firmware_build.start()'s own - see
        # that module for why Firmware Build is disabled outright in demo
        # mode rather than simulated.
        return {"started": False, "error": "Firmware builds are disabled on this demo instance."}
    result = await firmware_build.start(board, eid_hex, device_name, adv_interval_ms,
                                         tx_power_dbm, protection, battery_level if battery_level in (0, 1) else 1)
    if result.get("started"):
        # Remember this EID's settings so picking it again pre-fills the same
        # values instead of resetting to defaults - see firmware_store.py.
        firmware_store.record_build_settings(eid_hex, device_name, adv_interval_ms,
                                              tx_power_dbm, protection)
    return result


@router.get("/firmware/build/poll")
async def firmware_build_poll():
    return firmware_build.get_state()


@router.get("/firmware/build/download")
async def firmware_build_download():
    state = firmware_build.get_state()
    if state["phase"] != "done" or not state["artifact_path"]:
        raise HTTPException(404, "No completed build available - build one on the Firmware page first.")
    return FileResponse(state["artifact_path"], filename=state["download_name"],
                         media_type="application/octet-stream")


@router.get("/firmware/tracked")
@login_required
async def firmware_tracked(request: Request):
    """The Tracked Registrations panel - loaded via hx-trigger="load", reusing
    the same cached device list as /devices/table rather than fetching its own."""
    entries = [entry for entry in firmware_store.list_registered() if entry["keep_track"]]
    tracked = []
    if entries:
        try:
            devices = await get_devices()
        except Exception as e:
            logger.warning("Couldn't load the device list: %s", e)
            return templates.TemplateResponse(request, "firmware/_tracked_registrations.html", {"error": str(e)})
        tracked = [
            {**entry, "pair_date_str": datetime.fromtimestamp(entry["pair_date"]).strftime("%Y-%m-%d %H:%M:%S")}
            for entry in tracked_registrations.resolve_tracked_status(entries, devices)
        ]
    return templates.TemplateResponse(request, "firmware/_tracked_registrations.html", {"tracked": tracked})


@router.post("/firmware/tracked/{eid_hex}/untrack")
async def firmware_untrack(request: Request, eid_hex: str):
    firmware_store.set_keep_track(eid_hex, False)
    return await firmware_tracked(request)


@router.get("/firmware/zephyr-readme")
async def zephyr_readme(request: Request):
    readme_text = (REPO_ROOT / "ZephyrFirmware" / "README.md").read_text()
    return templates.TemplateResponse(request, "firmware/zephyr_readme.html", {
        "readme_text": readme_text,
    })
