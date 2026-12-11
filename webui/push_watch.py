"""Watches every FCM push (Auth/fcm_receiver.py's add_push_listener) for two
things the per-request callbacks don't cover:

- Sound acknowledgements for our own Play/Stop Sound: the tracker actually
  started ringing, didn't, or the stop reached it. Logged (so it shows on
  the Logs page) and pushed to the Devices page over /ws/locations.
- Pushes answering a request this app never sent - e.g. someone ringing or
  locating the tracker from the Find Hub app, or a request from another
  client using the same account. Logged at most once per device per 10
  minutes, to help explain things like random rings.

Runs on the FCM listener's thread; anything async is handed to the app's
event loop."""

import asyncio
import logging
import threading
import time

from Auth.fcm_receiver import add_push_listener
from NovaApi.ExecuteAction import sent_requests
from ProtoDecoders.decoder import parse_device_update_protobuf

logger = logging.getLogger(__name__)

_UNSOLICITED_EVERY_S = 10 * 60
_loop: asyncio.AbstractEventLoop | None = None
_lock = threading.Lock()
_last_unsolicited: dict[str, float] = {}


def install(loop: asyncio.AbstractEventLoop) -> None:
    global _loop
    _loop = loop
    add_push_listener(handle)


def _broadcast(message: dict) -> None:
    if _loop is None or _loop.is_closed():
        return
    from webui.ws import manager
    asyncio.run_coroutine_threadsafe(manager.broadcast(message), _loop)


def sound_outcome(kind: str, info) -> str | None:
    """"ringing", "not_ringing" or "stopped" from a sound acknowledgement,
    or None while it's only been accepted by Google."""
    started = info.soundStarted if info.HasField("soundStarted") else None
    other = info.soundStoppedOrFailed if info.HasField("soundStoppedOrFailed") else None
    if kind == "sound_start":
        if started is not None and started.HasField("executed"):
            return "ringing"
        if other is not None and (other.HasField("executed") or other.HasField("failure")):
            return "not_ringing"
    elif kind == "sound_stop" and other is not None and other.HasField("executed"):
        return "stopped"
    return None


_MESSAGES = {
    "ringing": "%s started ringing",
    "not_ringing": "%s didn't ring (the tracker didn't carry out the Play sound)",
    "stopped": "Stop sound reached %s",
}


def handle(hex_string: str) -> None:
    update = parse_device_update_protobuf(hex_string)
    request_uuid = update.fcmMetadata.requestUuid
    sent = sent_requests.lookup(request_uuid) if request_uuid else None

    if sent is not None:
        if sent["kind"] in ("sound_start", "sound_stop"):
            outcome = sound_outcome(sent["kind"], update.deviceMetadata.information.locationInformation)
            if outcome:
                logger.info(_MESSAGES[outcome], sent["name"] or sent["canonic_id"])
                _broadcast({"type": "sound_status", "canonic_id": sent["canonic_id"], "state": outcome})
        return

    name = update.deviceMetadata.userDefinedDeviceName or "a device"
    with _lock:
        now = time.time()
        if now - _last_unsolicited.get(name, 0) < _UNSOLICITED_EVERY_S:
            return
        _last_unsolicited[name] = now
    logger.info(
        "Push for %s answering a request this app didn't send (request %s...) - "
        "another client or the Find Hub app acted on it", name, (request_uuid or "none")[:8],
    )
