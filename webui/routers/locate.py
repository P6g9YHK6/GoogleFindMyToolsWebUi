import logging
import time

from fastapi import APIRouter, Request

from webui import device_location_store, settings_store
from webui.deps import locate_device
from webui.forwarders import config_store
from webui.templating import templates
from webui.ws import manager

logger = logging.getLogger("webui.locate")

router = APIRouter()


def _last_known(canonic_id: str) -> list[dict] | None:
    """What the cell showed before a locate that failed or found nothing, so
    neither one takes the last coordinates off the page."""
    last = device_location_store.get_last_location(canonic_id)
    return device_location_store.sort_newest_first(last["locations"]) if last else None


@router.post("/devices/{canonic_id}/locate")
async def locate(request: Request, canonic_id: str, name: str = ""):
    display_name = name or canonic_id
    device_cfg = config_store.get_device_config(canonic_id)
    alias = device_cfg.get("display_name") if device_cfg else None

    try:
        locations = await locate_device(
            canonic_id, display_name, phone_status=settings_store.load().get("phone_status", True),
        )
    except Exception as e:
        # Without this, any failure here (decrypt errors, expired tokens, a
        # network hiccup, ...) surfaced as a bare 500 with an empty "Last
        # locate result" cell - htmx doesn't swap error responses in by
        # default, so the real reason was only ever visible in server logs.
        logger.exception("Locate failed for %s", canonic_id)
        # No oob_swaps here - a failure doesn't touch what's persisted (see
        # the "A timeout/empty result must never clobber..." comment below),
        # so the separate Polled-at column (see _locate_cell.html) must stay
        # exactly as it was, not get OOB-replaced with this response's own
        # empty `locations`.
        return templates.TemplateResponse(request, "devices/_locate_cell.html", {
            "canonic_id": canonic_id,
            "name": display_name,
            "locations": _last_known(canonic_id),
            "error": str(e) or f"{type(e).__name__} (see server logs for details)",
        })

    fetched_at = int(time.time())
    fetched_at_str = None
    oob_swaps = False
    if locations:
        # A timeout/empty result must never clobber the last real fix
        # already on file - only persist an actual location, and only then
        # OOB-swap the Polled-at column (see _locate_cell.html) - for the
        # same reason as the error branch above, an empty result here must
        # leave it exactly as it was instead of blanking it out.
        device_location_store.set_last_location(canonic_id, locations, fetched_at)
        fetched_at_str = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(fetched_at))
        oob_swaps = True

    # Display-only, same as webui/routers/devices.py's page-load table - the
    # full `locations` list above is what's actually persisted; this is just
    # what's shown/broadcast, so the manual click and the page-load table
    # never disagree with each other. Newest first - see
    # device_location_store.sort_newest_first's own docstring.
    display_locations = locations
    if display_locations:
        display_locations = device_location_store.sort_newest_first(display_locations)

    if display_locations:
        await manager.broadcast({
            "type": "locate_result",
            "canonic_id": canonic_id,
            "name": display_name,
            "alias": alias,
            "locations": display_locations,
            "source": "manual",
        })

    return templates.TemplateResponse(request, "devices/_locate_cell.html", {
        "canonic_id": canonic_id,
        "name": display_name,
        "locations": display_locations or _last_known(canonic_id),
        "nothing_new": not display_locations,
        "fetched_at_str": fetched_at_str,
        "fetched_at_ts": fetched_at if oob_swaps else None,
        "oob_swaps": oob_swaps,
    })
