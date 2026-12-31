#
#  GoogleFindMyTools - A set of tools to interact with the Google Find My API
#  Copyright © 2024 Leon Böttger. All rights reserved.
#

"""Phone "locate" action (ExecuteActionType field 4): asks an Android phone
directly for its status. The phone answers over FCM with its battery level,
the Wi-Fi network it's on, the name of its SIM and its own location,
encrypted under a 16-byte key we send along with the request.

Field numbers and the crypto were worked out by the GoogleFindMy-HA
integration (jleinenbach/GoogleFindMy-HA, NovaApi/ExecuteAction/LocatePhone)
from live captures in Nov 2026, measured on one phone. The phone is
addressed by its Android ID (ExecuteActionScope.phone.androidId), which the
device list carries in identifierInformation.phoneInformation.androidId.
"""

import logging
import os
import threading
import unicodedata

from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from google.protobuf.message import DecodeError

from Auth.fcm_receiver import FcmReceiver
from NovaApi.ExecuteAction import sent_requests
from NovaApi.ExecuteAction.nbe_execute_action import client_id, serialize_action_request
from NovaApi.nova_request import nova_request
from NovaApi.scopes import NOVA_ACTION_API_SCOPE
from NovaApi.util import generate_random_uuid
from ProtoDecoders import DeviceUpdate_pb2
from ProtoDecoders.decoder import parse_device_update_protobuf

logger = logging.getLogger(__name__)

LOCATE_KEY_BYTES = 16
# What Android reports as the Wi-Fi name while the phone isn't connected.
_UNKNOWN_SSID = "<unknown ssid>"
# IEEE 802.11: an SSID is at most 32 octets.
_SSID_MAX_OCTETS = 32


PHONE_ID_PREFIX = "android-"


def phone_row_id(android_id: int) -> str:
    """Local id for a phone Google lists without a canonic id: a keyed hash
    of its Android ID (a hardware-bound identifier that shouldn't end up in
    devices.yaml, logs or URLs). The key is random per install, kept in the
    token cache, so the id stays stable across restarts."""
    import hashlib
    import hmac

    from Auth.token_cache import get_cached_value, set_cached_value

    key_hex = get_cached_value("phone_id_key")
    if not key_hex:
        key_hex = os.urandom(32).hex()
        set_cached_value("phone_id_key", key_hex)
    digest = hmac.new(bytes.fromhex(key_hex), str(android_id).encode(), hashlib.sha256).hexdigest()
    return PHONE_ID_PREFIX + digest[:20]


def _phone_action_request(android_id: int, fcm_token: str, request_uuid: str) -> DeviceUpdate_pb2.ExecuteActionRequest:
    request = DeviceUpdate_pb2.ExecuteActionRequest()
    request.scope.type = DeviceUpdate_pb2.DeviceType.ANDROID_DEVICE
    request.scope.phone.androidId = android_id

    request.requestMetadata.type = DeviceUpdate_pb2.DeviceType.ANDROID_DEVICE
    request.requestMetadata.requestUuid = request_uuid
    request.requestMetadata.fmdClientUuid = client_id
    request.requestMetadata.gcmRegistrationId.id = fcm_token
    request.requestMetadata.unknown = True
    return request


def create_phone_locate_request(android_id: int, fcm_token: str, request_uuid: str, key: bytes) -> str:
    request = _phone_action_request(android_id, fcm_token, request_uuid)
    request.action.phoneLocate.key = key
    return serialize_action_request(request)


def create_phone_ring_request(android_id: int, fcm_token: str, request_uuid: str, start: bool) -> str:
    request = _phone_action_request(android_id, fcm_token, request_uuid)
    (request.action.phoneRing if start else request.action.phoneStopRing).SetInParent()
    return serialize_action_request(request)


def ring_phone(android_id: int, start: bool, name: str | None = None) -> dict:
    """Ring (or stop ringing) a phone addressed by its Android ID."""
    request_uuid = generate_random_uuid()
    sent_requests.note(request_uuid, "phone_ring" if start else "phone_stop_ring", None, name)
    fcm_token = FcmReceiver().get_fcm_token()
    nova_request(NOVA_ACTION_API_SCOPE, create_phone_ring_request(android_id, fcm_token, request_uuid, start))
    return {"ok": True, "should_start": start}


def _clean_text(raw: bytes, max_octets: int | None = None) -> str | None:
    """UTF-8 text from the push, or None for anything empty, oversized or
    carrying control characters - this ends up in the UI and in forwarded
    requests."""
    if not raw or (max_octets is not None and len(raw) > max_octets + 2):
        return None
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None
    if any(unicodedata.category(c) == "Cc" for c in text):
        return None
    return text.strip() or None


def _wifi_ssid(hw) -> str | None:
    if not hw.HasField("wifi"):
        return None
    ssid = _clean_text(hw.wifi.ssid, _SSID_MAX_OCTETS)
    if ssid is None:
        return None
    # Android wraps a real SSID in one pair of double quotes.
    if len(ssid) >= 2 and ssid[0] == ssid[-1] == '"':
        ssid = ssid[1:-1]
    if not ssid or ssid == _UNKNOWN_SSID or len(ssid.encode("utf-8")) > _SSID_MAX_OCTETS:
        return None
    return ssid


def _battery_pct(hw) -> int | None:
    if not hw.HasField("battery"):
        return None
    level = hw.battery.level
    # 0 never comes over the wire (proto3 default), so it reads as no level.
    return level if 0 < level <= 100 else None


def decrypt_phone_location(envelope, key: bytes) -> dict | None:
    """The phone's own fix from DeviceHardwareInfo.encryptedLocation, or
    None if it's missing or doesn't decrypt. CBC has no integrity check, so
    the result is only trusted if it parses and the coordinates are sane."""
    if not envelope.HasField("encrypted"):
        return None
    iv = envelope.encrypted.iv
    ciphertext = envelope.encrypted.ciphertext
    if len(iv) != 16 or not ciphertext or len(ciphertext) % 16:
        return None
    try:
        decryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
        padded = decryptor.update(ciphertext) + decryptor.finalize()
        unpadder = padding.PKCS7(128).unpadder()
        plaintext = unpadder.update(padded) + unpadder.finalize()
        decoded = DeviceUpdate_pb2.PhoneLocationPlaintext()
        decoded.ParseFromString(plaintext)
    except (ValueError, DecodeError):
        return None
    if not decoded.HasField("position"):
        return None
    lat, lon = decoded.position.latitude, decoded.position.longitude
    if not (-90 <= lat <= 90 and -180 <= lon <= 180) or (lat == 0 and lon == 0):
        return None
    return {
        "latitude": lat,
        "longitude": lon,
        "accuracy": round(float(decoded.accuracyMeters), 1) if decoded.accuracyMeters > 0 else 0,
        "time": envelope.time.seconds if envelope.HasField("time") else None,
    }


def parse_phone_status(device_update, key: bytes) -> dict:
    """Battery, Wi-Fi, SIM name and the decrypted fix from the push that
    answers a phone locate. Each value is None when the phone didn't send
    it; the unencrypted ones don't depend on the location decrypting."""
    hw = device_update.deviceMetadata.hardwareInfo
    return {
        "battery_pct": _battery_pct(hw),
        "wifi_ssid": _wifi_ssid(hw),
        "sim_name": _clean_text(hw.sim.displayName) if hw.HasField("sim") else None,
        "location": decrypt_phone_location(hw.encryptedLocation, key) if hw.HasField("encryptedLocation") else None,
    }


def get_phone_status(android_id: int, name: str, timeout: float = 60, capture: dict | None = None) -> dict | None:
    """Send a phone locate and wait for the phone's answer. None on timeout
    (the phone is offline, or Google never forwarded the request).
    `capture`, if given, gets "timed_out" and the push connection's state
    on a timeout, for the debug export."""
    logger.info("Requesting phone status for %s...", name)

    result = None
    received = threading.Event()
    request_uuid = generate_random_uuid()
    sent_requests.note(request_uuid, "phone_status", None, name)
    key = os.urandom(LOCATE_KEY_BYTES)
    receiver = FcmReceiver()

    def handle_response(response):
        nonlocal result
        device_update = parse_device_update_protobuf(response)
        if device_update.fcmMetadata.requestUuid != request_uuid:
            return
        result = parse_phone_status(device_update, key)
        hw = device_update.deviceMetadata.hardwareInfo
        # Which fields the phone sent and which survived parsing - presence
        # only, never the values (Wi-Fi and SIM names are personal data).
        logger.info(
            "Phone status for %s answered: battery=%s wifi=%s sim=%s (sent=%s, %s bytes) own_fix=%s",
            name, result["battery_pct"] is not None, result["wifi_ssid"] is not None,
            result["sim_name"] is not None, hw.HasField("sim"), len(hw.sim.displayName),
            result["location"] is not None,
        )
        received.set()

    fcm_token = receiver.register_for_location_updates(handle_response)
    pushes_before = receiver.pushes_received()
    try:
        nova_request(NOVA_ACTION_API_SCOPE, create_phone_locate_request(android_id, fcm_token, request_uuid, key))
        if not received.is_set():
            logger.info("Phone status request for %s accepted by Google, waiting up to %ss for the phone.", name, timeout)
        if not received.wait(timeout=timeout):
            logger.warning("Timed out after %ss waiting for phone status of %s. %s",
                           timeout, name, receiver.diagnostics(pushes_before))
            if capture is not None:
                capture["timed_out"] = True
                capture["push_status"] = receiver.status(pushes_before)
            return None
        return result
    finally:
        receiver.unregister_callback(handle_response)
