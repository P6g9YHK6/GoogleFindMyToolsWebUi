import asyncio
import logging
import os
import pathlib
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from webui import (
    auth_state,
    browser_provisioning,
    config,
    demo_mode,
    eid_upload,
    esp_idf_provisioning,
    firmware_build,
    log_capture,
    mqtt_bridge,
    notify,
    push_watch,
    scheduler,
    settings_registry,
    settings_store,
    staleness,
    update_check,
    ws,
)
from webui.auth_middleware import BasicAuthMiddleware, SameOriginMiddleware
from webui.forwarders import config_store
from webui.routers import (
    apple,
    auth,
    debug_export,
    devices,
    firmware,
    locate,
    logs,
    manage,
    metrics,
    register,
    scout,
    settings,
    sound,
    tools,
    vnc_proxy,
)
from webui.yaml_io import StoreUnreadable

# Every module across the app (webui.*, Auth.*, NovaApi.*, ...) logs through
# the standard `logging` module and propagates up to root - this is the one
# place that turns those calls into something visible at all. Without it,
# only WARNING+ would reach Python's built-in last-resort stderr handler and
# anything at INFO (e.g. "Requesting location data for X...") would be
# silently dropped instead of showing up in `docker logs` the way the prints
# they replaced used to. Set up before uvicorn's own dictConfig runs (this
# module is imported first), so it doesn't get skipped as a no-op.
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
# httpx logs every request's full URL at INFO, and a forwarding URL can carry
# an access token and the coordinates being forwarded.
logging.getLogger("httpx").setLevel(logging.WARNING)

BASE_DIR = pathlib.Path(__file__).parent


@asynccontextmanager
async def lifespan(app: FastAPI):
    notify.configure_apprise_logging(env=settings_store.apprise_env())
    log_capture.configure_log_capture()
    staleness_task = None
    eid_upload_task = None
    update_task = None
    if not demo_mode.is_demo_mode():
        # Nothing legitimate to poll in demo mode - every device is fake and
        # nothing is ever actually persisted (see webui/device_store.py) -
        # and skipping both avoids a poll/sweep loop ticking forever against
        # fake data with nothing real to show for it.
        scheduler.start_all()
        # Sound confirmations and pushes nobody here asked for (see
        # webui/push_watch.py) - just a hook, opens no connection itself.
        push_watch.install(asyncio.get_running_loop())
        # Independent of scheduler.start_all() above - see webui/staleness.py's
        # own docstring for why a device with no forwarding endpoints (never
        # polled by any of that module's per-device loops) still needs this.
        staleness_task = asyncio.create_task(staleness.sweep_loop())
        # On by default, returns straight away with EID_UPLOAD=off, see webui/eid_upload.py.
        eid_upload_task = asyncio.create_task(eid_upload.upload_loop())
        # Footer "Update available" chip, returns straight away for a local build or UPDATE_CHECK=off.
        update_task = asyncio.create_task(update_check.check_loop())
        # Home Assistant over MQTT, only connects if an endpoint asks for it.
        mqtt_bridge.start(asyncio.get_running_loop())
        # Reclaim anything that grew while the app was down: a /firmware volume
        # (firmware_builds and the on-demand ESP-IDF toolchain, see config.py's
        # GFMT_FIRMWARE_* / GFMT_ESP_IDF_IDLE_TTL_S) shouldn't need a manual
        # prune. First runs one-time relocation of any pre-move leftovers still
        # sitting in DATA_DIR (can be a multi-GB cross-device copy on first
        # run, all local - everything is a no-op when there's nothing to do),
        # then the cleanup sweeps. All off the event loop, before serving.
        await asyncio.to_thread(esp_idf_provisioning.migrate_legacy_dirs)
        await asyncio.to_thread(firmware_build.migrate_legacy_builds_dir)
        await asyncio.to_thread(firmware_build.prune_old_builds)
        await asyncio.to_thread(esp_idf_provisioning.cleanup_if_stale)
    yield
    scheduler.stop_all()
    mqtt_bridge.stop()
    if staleness_task is not None:
        staleness_task.cancel()
    if eid_upload_task is not None:
        eid_upload_task.cancel()
    if update_task is not None:
        update_task.cancel()
    await browser_provisioning.on_shutdown()


app = FastAPI(title="GoogleFindMyToolsWebUi", lifespan=lifespan)
app.add_middleware(SameOriginMiddleware)
app.add_middleware(BasicAuthMiddleware)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

app.include_router(devices.router)
app.include_router(locate.router)
app.include_router(sound.router)
app.include_router(manage.router)
app.include_router(tools.router)
app.include_router(scout.router)
app.include_router(apple.router)
app.include_router(register.router)
app.include_router(firmware.router)
app.include_router(auth.router)
app.include_router(debug_export.router)
app.include_router(settings.router)
app.include_router(logs.router)
app.include_router(metrics.router)
app.include_router(vnc_proxy.router)


@app.exception_handler(StoreUnreadable)
async def store_unreadable(_request: Request, exc: StoreUnreadable):
    return PlainTextResponse(str(exc), status_code=503)


@app.get("/health")
async def health():
    """Readiness probe for Docker's HEALTHCHECK (see docker/web/healthcheck.py)
    - beyond just confirming the app is up and answering, checks a handful
    of ways it can keep answering fine while silently broken underneath:
    a device's polling task crashed (webui/scheduler.py), forwarding.yaml
    or auth.yaml failed to load (webui/forwarders/config_store.py,
    Auth/token_cache.py), or the data directory stopped being writable.
    Every check here is in-memory/stat-only - no blocking I/O, no network
    calls - so this stays safe to poll every 30s. Exempt from
    BasicAuthMiddleware (see webui/auth_middleware.py) since the
    container's own healthcheck can't practically carry credentials."""
    problems = []
    if dead := scheduler.dead_tasks():
        problems.append(f"{len(dead)} device polling task(s) crashed")
    if not config_store.last_load_ok():
        problems.append("devices.yaml failed to load")
    if not settings_registry.file_ok():
        problems.append("config.yaml failed to load")
    if not auth_state.auth_store_ok():
        problems.append("auth.yaml failed to load")
    # Moot in demo mode - nothing is ever actually written to DATA_DIR (see
    # webui/device_store.py), so a demo deployment mounting it read-only for
    # extra safety shouldn't be reported unhealthy over it.
    if not demo_mode.is_demo_mode() and not os.access(config.DATA_DIR, os.W_OK):
        problems.append(f"{config.DATA_DIR} is not writable")

    if problems:
        return JSONResponse({"status": "unhealthy", "problems": problems}, status_code=503)
    return {"status": "ok"}


@app.websocket("/ws/locations")
async def ws_locations(websocket: WebSocket):
    await ws.manager.connect(websocket)
    try:
        while True:
            # Client doesn't send anything meaningful; just keep the socket open.
            await websocket.receive_text()
    except WebSocketDisconnect:
        await ws.manager.disconnect(websocket)


@app.websocket("/ws/provision")
async def ws_provision(websocket: WebSocket):
    await ws.provision_manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await ws.provision_manager.disconnect(websocket)


@app.websocket("/ws/firmware")
async def ws_firmware(websocket: WebSocket):
    await ws.firmware_manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await ws.firmware_manager.disconnect(websocket)
