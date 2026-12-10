"""Placeholder: endpoint for future ESP32 "scouts" - small boards left
around the house that scan for this account's trackers over Bluetooth and
report what they hear, so the app gets data Google's network never sends:
signal strength (presence per room), the battery level and unwanted
tracking mode a tracker advertises in its FMDN hashed flags byte, and a
"seen just now" time. The same scouts are the place to read a tracker's
state over GATT (Beacon Actions) and to do precision finding.

Not implemented yet: answers 501. Planned payload, one POST per scan
window:

    {
      "scout_id": "kitchen-esp32",
      "sightings": [
        {"service_data": "40<20-byte EID hex><flags byte hex>", "rssi": -67, "seen_at": 1796900000}
      ]
    }

The server will match each EID against the trackers it knows (their EIK is
already cached for decrypting reports), decode the flags byte with that
EIK, and keep the newest sighting per tracker and scout."""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter()


@router.post("/api/scout/sightings")
async def scout_sightings():
    return JSONResponse(
        {"error": "ESP32 scout support isn't implemented yet"},
        status_code=501,
    )
