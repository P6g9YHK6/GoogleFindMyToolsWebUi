#
#  GoogleFindMyTools - A set of tools to interact with the Google Find My API
#  Copyright © 2024 Leon Böttger. All rights reserved.
#

"""The request IDs this process sent recently, so a push can be matched to
what asked for it - a sound acknowledgement to its Play/Stop Sound, or a
push nobody here asked for (see webui/push_watch.py)."""

import threading
import time

_KEEP_S = 15 * 60
_lock = threading.Lock()
_sent: dict[str, dict] = {}


def note(request_uuid: str, kind: str, canonic_id: str | None = None, name: str | None = None) -> None:
    now = time.time()
    with _lock:
        for uuid in [u for u, e in _sent.items() if now - e["at"] > _KEEP_S]:
            del _sent[uuid]
        _sent[request_uuid] = {"kind": kind, "canonic_id": canonic_id, "name": name, "at": now}


def lookup(request_uuid: str) -> dict | None:
    with _lock:
        return _sent.get(request_uuid)


def clear() -> None:
    with _lock:
        _sent.clear()
