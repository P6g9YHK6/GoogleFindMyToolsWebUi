"""Per-device encryption status: whether the last locate could decrypt the
device's reports, and if not, which key is the problem. Kept in devices.yaml
under each device's "crypto" sub-key, set by webui/deps.py's locate_device
on every locate, shown as a chip on the Devices page, and logged as a
WARNING (so it goes out through Apprise) when a device goes from fine to
broken, once, not on every poll.

The states follow the failure messages of SpotApi/identity_key.py and
NovaApi/ExecuteAction/LocateTracker/decrypt_locations.py - see classify()."""

import logging
import time

from cryptography.exceptions import InvalidTag

from webui import device_store

logger = logging.getLogger(__name__)

OK = "ok"
SHARED_KEY_MISSING = "shared_key_missing"
TRACKER_KEY_OUTDATED = "tracker_key_outdated"
OWNER_KEY_UNAVAILABLE = "owner_key_unavailable"
DECRYPT_FAILED = "decrypt_failed"

# (chip label, what to do about it) per broken state.
LABELS: dict[str, tuple[str, str]] = {
    SHARED_KEY_MISSING: (
        "Key locked",
        "The end-to-end encryption key isn't unlocked for this app yet - redo the shared key step "
        "(screen lock PIN) on the Config page.",
    ),
    TRACKER_KEY_OUTDATED: (
        "Key outdated",
        "This tracker was encrypted with an older owner key (the account's encrypted data was reset "
        "since). It can't be decrypted anymore - remove it in the Find Hub app and register it again.",
    ),
    OWNER_KEY_UNAVAILABLE: (
        "Owner key",
        "None of the cached owner key versions decrypts this tracker - sign in again on the Config "
        "page so the current owner key gets fetched.",
    ),
    DECRYPT_FAILED: (
        "Decrypt failed",
        "Google returned reports but none of them decrypted - usually the tracker's key or clock "
        "doesn't match what was registered.",
    ),
}


def classify(error: BaseException) -> str | None:
    """The broken state a locate exception means, or None if it isn't an
    encryption problem at all (network, timeout, auth...)."""
    if isinstance(error, InvalidTag):
        return DECRYPT_FAILED
    message = str(error).lower()
    if "but the current owner key version is" in message:
        return TRACKER_KEY_OUTDATED
    if "failed to decrypt identity key" in message:
        return OWNER_KEY_UNAVAILABLE
    if "shared key" in message or "shared_key" in message or "not unlocked" in message or "is locked" in message:
        return SHARED_KEY_MISSING
    if "mac check failed" in message or "decrypt" in message:
        return DECRYPT_FAILED
    return None


def get(canonic_id: str) -> dict | None:
    entry = device_store.load().get("devices", {}).get(canonic_id) or {}
    return entry.get("crypto")


def _set(canonic_id: str, state: str, detail: str = "") -> str | None:
    previous: list[str | None] = [None]

    def _mutate(entry: dict) -> None:
        old = entry.get("crypto") or {}
        previous[0] = old.get("state")
        if old.get("state") == state:
            return
        entry["crypto"] = {"state": state, "since": int(time.time()), "detail": detail[:300]}

    device_store.mutate_device(canonic_id, _mutate)
    return previous[0]


def record_ok(canonic_id: str, name: str) -> None:
    previous = _set(canonic_id, OK)
    if previous not in (None, OK):
        logger.info("Encryption for %s works again", name)


def record_failure(canonic_id: str, name: str, error: BaseException) -> None:
    state = classify(error)
    if state is None:
        return
    previous = _set(canonic_id, state, str(error))
    if previous != state:
        label, hint = LABELS[state]
        logger.warning("Encryption problem for %s: %s. %s", name, label, hint)


def chip(canonic_id: str) -> dict | None:
    """What the Devices page shows: None while fine or unknown."""
    status = get(canonic_id)
    if not status or status.get("state") in (None, OK) or status["state"] not in LABELS:
        return None
    label, hint = LABELS[status["state"]]
    return {"state": status["state"], "label": label, "hint": hint, "since": status.get("since")}
