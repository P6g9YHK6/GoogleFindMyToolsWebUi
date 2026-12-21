import os

import pytest
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from FMDNCrypto.eid_generator import generate_eid
from FMDNCrypto.sha import calculate_truncated_sha256
from ProtoDecoders import DeviceUpdate_pb2
from SpotApi import identity_key, key_check
from SpotApi.CreateBleDevice.config import mcu_fast_pair_model_id
from SpotApi.CreateBleDevice.util import flip_bits
from webui.routers import tools

OWNER_KEY = bytes(range(32))
EIK = bytes(range(100, 132))


def _encrypt(key: bytes, plaintext: bytes) -> bytes:
    iv = os.urandom(12)
    return iv + AESGCM(key).encrypt(iv, plaintext, None)


def _device_list(canonic_id="tag-1", owner_key=OWNER_KEY, derived=True, mcu=False):
    device_list = DeviceUpdate_pb2.DevicesList()
    device = device_list.deviceMetadata.add()
    device.identifierInformation.type = DeviceUpdate_pb2.IDENTIFIER_SPOT
    device.identifierInformation.canonicIds.canonicId.add(id=canonic_id)
    reg = device.information.deviceRegistration
    encrypted = _encrypt(owner_key, EIK)
    reg.encryptedUserSecrets.encryptedIdentityKey = flip_bits(encrypted, True) if mcu else encrypted
    reg.encryptedUserSecrets.ownerKeyVersion = 2
    if mcu:
        reg.fastPairModelId = mcu_fast_pair_model_id
    if derived:
        reg.recoveryKey = calculate_truncated_sha256(EIK, 0x01)
        reg.ringKey = calculate_truncated_sha256(EIK, 0x02)
        reg.unwantedTrackingKey = calculate_truncated_sha256(EIK, 0x03)
    return device_list


@pytest.fixture(autouse=True)
def _owner_keys(monkeypatch):
    monkeypatch.setattr(key_check, "get_owner_key", lambda owner_key_version=-1: OWNER_KEY)
    monkeypatch.setattr(key_check, "get_cached_values_with_prefix", lambda prefix: {})
    identity_key.clear_identity_key_cache()


def test_matching_keys_report_ok():
    report = key_check.check_tracker_keys(_device_list(), "tag-1")
    assert report["status"] == "ok"
    assert report["opened_with"] == "current owner key"
    assert report["stored_keys"] == {"recovery": True, "ring": True, "unwanted_tracking": True}
    assert report["fingerprint"] == key_check.fingerprint(EIK)
    assert report["static_eid"] is None
    assert EIK.hex() not in repr(report)


def test_a_stored_key_that_disagrees_is_flagged():
    device_list = _device_list()
    device_list.deviceMetadata[0].information.deviceRegistration.ringKey = b"\x00" * 8
    assert key_check.check_tracker_keys(device_list, "tag-1")["stored_keys"]["ring"] is False


def test_keys_google_did_not_send_are_none():
    report = key_check.check_tracker_keys(_device_list(derived=False), "tag-1")
    assert report["stored_keys"] == {"recovery": None, "ring": None, "unwanted_tracking": None}


def test_falls_back_to_the_trackers_owner_key_version(monkeypatch):
    other = bytes(32)
    monkeypatch.setattr(key_check, "get_owner_key",
                        lambda owner_key_version=-1: OWNER_KEY if owner_key_version == 2 else other)
    report = key_check.check_tracker_keys(_device_list(), "tag-1")
    assert report["opened_with"] == "owner key version 2"


def test_undecryptable_lists_what_was_tried(monkeypatch):
    monkeypatch.setattr(key_check, "get_owner_key", lambda owner_key_version=-1: bytes(32))
    report = key_check.check_tracker_keys(_device_list(), "tag-1")
    assert report["status"] == "undecryptable"
    assert report["tried"] == ["current owner key", "owner key version 2"]


def test_mcu_tracker_reports_its_static_eid():
    report = key_check.check_tracker_keys(_device_list(mcu=True), "tag-1")
    assert report["status"] == "ok" and report["is_mcu"] is True
    assert report["static_eid"] == generate_eid(EIK, 0).hex()


def test_cache_agreement_after_a_locate():
    device_list = _device_list()
    reg = device_list.deviceMetadata[0].information.deviceRegistration
    assert key_check.check_tracker_keys(device_list, "tag-1")["cache_agrees"] is None
    identity_key._identity_key_cache[identity_key._cache_key(reg.encryptedUserSecrets, False)] = EIK
    assert key_check.check_tracker_keys(device_list, "tag-1")["cache_agrees"] is True


def test_unknown_phone_and_keyless_devices():
    assert key_check.check_tracker_keys(_device_list(), "nope")["status"] == "not_found"
    device_list = _device_list()
    device_list.deviceMetadata[0].information.deviceRegistration.encryptedUserSecrets.encryptedIdentityKey = b""
    assert key_check.check_tracker_keys(device_list, "tag-1")["status"] == "no_keys"


def test_key_check_route_matches_firmware_builds(client, monkeypatch):
    device_list = _device_list(mcu=True)
    monkeypatch.setattr(tools, "request_device_list", lambda: device_list.SerializeToString().hex())
    monkeypatch.setattr(tools.firmware_store, "list_registered",
                        lambda: [{"eid_hex": generate_eid(EIK, 0).hex()}])
    page = client.post("/tools/key-check", data={"canonic_id": "tag-1"}).text
    assert "decrypts" in page and "1 registration uses this key here" in page
    assert EIK.hex() not in page


def test_key_check_route_shows_errors(client, monkeypatch):
    def boom():
        raise RuntimeError("no network")
    monkeypatch.setattr(tools, "request_device_list", boom)
    assert "no network" in client.post("/tools/key-check", data={"canonic_id": "tag-1"}).text


def test_tools_page_lists_only_google_trackers(client, monkeypatch):
    monkeypatch.setattr(tools, "fetch_device_details", lambda: [
        {"canonic_id": "t", "name": "Keys", "is_phone": False},
        {"canonic_id": "p", "name": "Phone", "is_phone": True},
        {"canonic_id": "f", "name": "Buds", "is_phone": False, "is_fast_pair": True},
        {"canonic_id": "a", "name": "Apple tag", "is_phone": False, "networks": ["apple"]},
    ])
    page = client.get("/tools/key-check/form").text
    assert 'value="t"' in page
    assert 'value="p"' not in page and 'value="f"' not in page and 'value="a"' not in page


def test_key_check_form_says_when_the_list_failed(client, monkeypatch):
    def boom():
        raise RuntimeError("offline")
    monkeypatch.setattr(tools, "fetch_device_details", boom)
    assert "Couldn't load your device list" in client.get("/tools/key-check/form").text
