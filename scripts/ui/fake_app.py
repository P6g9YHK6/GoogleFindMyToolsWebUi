"""The real app with a made-up account behind it, for the browser tests that demo
mode can't cover: saving to disk, reloading, sending, flashing, and Google failing.

    python scripts/ui/fake_app.py [port, 4322]

Everything it writes goes to a temporary folder. Only what would leave the machine
is replaced. The tests drive it over a few extra routes:

    POST /__fake/reset      forget everything, then take the account below from the JSON body
    POST /__fake/set        change parts of it
    POST /__fake/broadcast  {"channel": "manager", "message": {...}} to every open page
    GET  /__fake/calls      what was asked of Google
    ANY  /__fake/hook       somewhere to forward to, GET /__fake/sent lists what came in
"""

import os
import pathlib
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
TEMP = tempfile.TemporaryDirectory(prefix="gfmt-fake-app-")

# Paths and settings are read once, when webui is imported.
for name in ("DATA", "FIRMWARE", "SECRETS"):
    folder = pathlib.Path(TEMP.name, name.lower())
    folder.mkdir()
    os.environ[f"GFMT_{name}_DIR"] = str(folder)
os.environ.update(GFMT_NONINTERACTIVE="1", QUERY_THROTTLE_MAX="0", QUERY_MIN_SPREAD_S="0",
                  EID_UPLOAD="off", UPDATE_CHECK="off")
for name in ("DEMO_MODE", "HTTP_USER", "HTTP_PASSWORD", "HTTPS_ENABLED", "APPRISE_URLS"):
    os.environ.pop(name, None)

import uvicorn  # noqa: E402
from fastapi import Request  # noqa: E402
from starlette.responses import JSONResponse, Response  # noqa: E402

from NovaApi.ExecuteAction.LocateTracker.decrypt_locations import create_map_links  # noqa: E402
from SpotApi.UpdateBleDevice import update_ble_device  # noqa: E402
from webui import config, firmware_build, scheduler, ws  # noqa: E402
from webui.device_list_cache import device_list_cache  # noqa: E402
from webui.main import app  # noqa: E402


def device(canonic_id: str, name: str, **more) -> dict:
    return {
        "name": name, "canonic_id": canonic_id, "last_seen": None, "is_phone": False, "image_url": None,
        "device_type": "DEVICE_TYPE_KEYS", "type_id": 4, "manufacturer": "Chipolo", "model": "ONE", "carrier": None,
        "codename": None, "imei": None, "registered_at": None, "access": [], **more,
    }


def fresh() -> dict:
    return {
        "signed_in": True,
        "devices": [device("real-keys", "Keys"), device("real-bag", "Bag"),
                    device("real-phone", "Pixel", is_phone=True, device_type=None, carrier="Carrier")],
        "locations": [{"latitude": 46.5, "longitude": 6.6, "accuracy": 12}],
        "list_error": None, "locate_error": None, "google_error": None,
        # {"path prefix": [status, content type, body]}
        "fail": {},
    }


state = fresh()
calls: list = []
sent: list = []


def fake_device_list(*_):
    if state["list_error"]:
        raise RuntimeError(state["list_error"])
    return [dict(d) for d in state["devices"]]


async def fake_locate(canonic_id, name, *_, **__):
    calls.append(["locate", canonic_id])
    if state["locate_error"]:
        raise RuntimeError(state["locate_error"])
    return [{
        "altitude": None, "is_semantic": False, "semantic_name": None, "status": "LAST_KNOWN", "status_id": 1,
        "is_own_report": False, "time": int(time.time()) - 60 * n,
        "map_links": create_map_links(loc["latitude"], loc["longitude"]) if loc.get("latitude") is not None else None,
        **{"latitude": None, "longitude": None, "accuracy": None}, **loc,
    } for n, loc in enumerate(state["locations"])]


async def fake_sound(canonic_id, should_start, *_, **__):
    calls.append(["sound", canonic_id, should_start])
    return {"ok": True}


REPLACED = {
    "is_logged_in": lambda: state["signed_in"],
    "request_device_list": lambda *_, **__: "",
    "parse_device_list_protobuf": lambda *_: None,
    "get_device_details": fake_device_list,
    "locate_device": fake_locate,
    "set_sound": fake_sound,
}
# Each module holds its own reference to what it imported by name.
for module in [m for name, m in list(sys.modules.items()) if name.split(".")[0] == "webui"]:
    for name, fake in REPLACED.items():
        if hasattr(module, name):
            setattr(module, name, fake)


def google_change(name: str, change):
    def fake(canonic_id, *args, **kwargs):
        calls.append([name, canonic_id, *args])
        if state["google_error"]:
            raise RuntimeError(state["google_error"])
        change(next(d for d in state["devices"] if d["canonic_id"] == canonic_id), *args)
    setattr(update_ble_device, name, fake)


google_change("set_lost_mode", lambda d, on: d.update(lost_mode=on))
google_change("set_contact_info", lambda d, *_: None)
google_change("set_description", lambda d, name, *_: d.update(name=name))
google_change("delete_device", lambda d: state["devices"].remove(d))


class Failing:
    """Answers with an error for the paths in state["fail"]."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            for prefix, (status, kind, body) in state["fail"].items():
                if scope["path"].startswith(prefix):
                    return await Response(body, status, media_type=kind)(scope, receive, send)
        await self.app(scope, receive, send)


app.add_middleware(Failing)


@app.post("/__fake/reset")
async def reset(request: Request):
    for file in config.DATA_DIR.glob("*.yaml"):
        file.unlink()
    for canonic_id in list(scheduler._tasks):
        scheduler.restart_device(canonic_id)  # nothing on disk anymore, so this only stops it
    calls.clear()
    sent.clear()
    state.update(fresh())
    firmware_build._state.update(phase="idle", message="", percent=0, error=None, artifact_path=None,
                                 download_name=None, built_chip=None)
    return await change(request)


@app.post("/__fake/set")
async def change(request: Request):
    given = await request.json()
    build = given.pop("build", None)
    if build is not None:
        artifact = config.GFMT_FIRMWARE_DIR / "fake.bin"
        artifact.write_bytes(b"\xe9firmware")
        firmware_build._state.update(phase="done", percent=100, message="Done", artifact_path=str(artifact),
                                     download_name="fake.bin", built_chip="esp32", **build)
    if "devices" in given:
        given["devices"] = [device(d.pop("canonic_id"), d.pop("name"), **d) for d in given["devices"]]
    unknown = set(given) - set(state)
    if unknown:
        return JSONResponse({"detail": f"no such setting: {unknown}"}, 400)
    state.update(given)
    device_list_cache.invalidate()
    return {"ok": True}


@app.post("/__fake/broadcast")
async def broadcast(request: Request):
    given = await request.json()
    await getattr(ws, given["channel"]).broadcast(given["message"])
    return {"ok": True}


@app.get("/__fake/calls")
async def list_calls():
    return calls


@app.get("/__fake/sent")
async def list_sent():
    return sent


@app.api_route("/__fake/hook", methods=["GET", "POST"])
async def hook(request: Request):
    sent.append({"method": request.method, "query": dict(request.query_params), "body": (await request.body()).decode()})
    return Response("ok", media_type="text/plain")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]) if len(sys.argv) > 1 else 4322)
