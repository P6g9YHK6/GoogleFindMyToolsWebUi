#
#  GoogleFindMyTools - A set of tools to interact with the Google Find My API
#  Copyright © 2024 Leon Böttger. All rights reserved.
#
"""Read-only check of the key material Google holds for one tracker,
after GoogleFindMy-HA's check_device_keys: for a tracker that's heard but
never located, it answers whether the identity key decrypts, with which
owner key, and whether the keys Google stores with it agree with it.

Nothing is written or sent besides what a locate already does (the owner
key lookup may fill the token cache on a miss). The report holds yes/no
answers, versions, counts and a short fingerprint of the identity key,
never a key itself."""

import hashlib

from Auth.token_cache import get_cached_values_with_prefix
from FMDNCrypto.eid_generator import generate_eid
from FMDNCrypto.sha import calculate_truncated_sha256
from ProtoDecoders import DeviceUpdate_pb2
from SpotApi.GetEidInfoForE2eeDevices.get_owner_key import get_owner_key, get_owner_key_from_wrapped_blob
from SpotApi.identity_key import _cache_key, _decrypt_identity_key, _identity_key_cache, is_mcu_tracker

# What FMDN derives from the identity key (sha.calculate_truncated_sha256
# operation byte), and where DeviceRegistration keeps each.
_DERIVED_KEYS = (
    ("recovery", 0x01, "recoveryKey"),
    ("ring", 0x02, "ringKey"),
    ("unwanted_tracking", 0x03, "unwantedTrackingKey"),
)


def fingerprint(key: bytes) -> str:
    """8 hex characters to tell keys apart without showing one."""
    return hashlib.sha256(key).hexdigest()[:8]


def find_device(device_list, canonic_id: str):
    for device in device_list.deviceMetadata:
        if any(c.id == canonic_id for c in device.identifierInformation.canonicIds.canonicId):
            return device
    return None


def _owner_key_attempts(owner_key_version: int):
    """(label, owner key getter) in the order identity_key.py tries them."""
    yield "current owner key", get_owner_key
    yield f"owner key version {owner_key_version}", lambda: get_owner_key(owner_key_version=owner_key_version)
    for name, blob_hex in sorted(get_cached_values_with_prefix("encrypted_owner_key_v").items()):
        yield f"vault {name.removeprefix('encrypted_')}", (
            lambda blob_hex=blob_hex: get_owner_key_from_wrapped_blob(bytes.fromhex(blob_hex)))


def _decrypt(registration, is_mcu: bool) -> tuple[bytes | None, str | None, list[str]]:
    """The identity key, the owner key that opened it, and what was tried."""
    secrets = registration.encryptedUserSecrets
    tried = []
    for label, owner_key in _owner_key_attempts(secrets.ownerKeyVersion):
        tried.append(label)
        try:
            return _decrypt_identity_key(owner_key(), secrets, is_mcu), label, tried
        except Exception:  # noqa: BLE001 - a wrong key fails the AES-GCM tag, try the next
            continue
    return None, None, tried


def check_tracker_keys(device_list, canonic_id: str) -> dict:
    """The report for one tracker of a parsed DevicesList. `status` is
    "not_found", "phone", "no_keys", "undecryptable" or "ok"."""
    device = find_device(device_list, canonic_id)
    if device is None:
        return {"status": "not_found"}
    if device.identifierInformation.type == DeviceUpdate_pb2.IDENTIFIER_ANDROID:
        return {"status": "phone"}
    registration = device.information.deviceRegistration
    secrets = registration.encryptedUserSecrets
    if not secrets.encryptedIdentityKey:
        return {"status": "no_keys"}

    is_mcu = is_mcu_tracker(registration)
    rotation = registration.keyRotationInformation
    report: dict = {
        "is_mcu": is_mcu,
        "owner_key_version": secrets.ownerKeyVersion,
        "rotated_keys": len(rotation.rotatedEIKs),
        "key_rotation_needed": rotation.keyRotationNeeded,
        "pair_date": registration.pairDate or None,
    }
    identity_key, opened_with, tried = _decrypt(registration, is_mcu)
    report["tried"] = tried
    if identity_key is None:
        return {**report, "status": "undecryptable"}

    stored = {}
    for name, operation, field in _DERIVED_KEYS:
        value = getattr(registration, field)
        stored[name] = None if not value else value == calculate_truncated_sha256(identity_key, operation)
    cached = _identity_key_cache.get(_cache_key(secrets, is_mcu))
    report.update({
        "status": "ok",
        "opened_with": opened_with,
        "fingerprint": fingerprint(identity_key),
        # True/False per key, None when Google didn't send that key.
        "stored_keys": stored,
        # None when no locate has decrypted this key yet in this process.
        "cache_agrees": None if cached is None else cached == identity_key,
        # A tracker registered by this project advertises one static EID.
        "static_eid": generate_eid(identity_key, 0).hex() if is_mcu else None,
    })
    return report
