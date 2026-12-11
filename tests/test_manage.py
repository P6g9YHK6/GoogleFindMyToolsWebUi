import logging

import pytest

from SpotApi.UpdateBleDevice import update_ble_device
from webui import device_store, lost_mode, settings_store
from webui.routers import manage

TAG = {"canonic_id": "tag-1", "name": "Keys", "is_phone": False, "type_id": 4, "image_url": "https://img"}
PHONE = {"canonic_id": "phone-1", "name": "Pixel", "is_phone": True}


@pytest.fixture
def calls(client, monkeypatch):
    log = []
    monkeypatch.setattr(manage, "fetch_device_details", lambda: [TAG, PHONE])
    for fn in ("set_lost_mode", "set_contact_info", "set_description", "delete_device"):
        monkeypatch.setattr(update_ble_device, fn, lambda *a, _fn=fn: log.append((_fn, *a)))
    return log


def test_lost_mode_on_also_sends_the_default_contact(client, calls, monkeypatch):
    monkeypatch.setattr(settings_store, "load", lambda: {"lost_contact_phone_number": "+41 79", "lost_contact_message": "Call me", "lost_contact_email": ""})
    resp = client.post("/devices/tag-1/lost-mode", data={"enabled": "1"})
    assert ("set_lost_mode", "tag-1", True) in calls
    assert ("set_contact_info", "tag-1", "+41 79", "Call me", "") in calls
    assert "lost mode on" in resp.text


def test_device_contact_overrides_the_default_per_field(client, calls, monkeypatch):
    monkeypatch.setattr(settings_store, "load", lambda: {"lost_contact_phone_number": "+41 79", "lost_contact_message": "Call me", "lost_contact_email": "a@b.c"})
    client.post("/devices/tag-1/lost-contact", data={"message": "Bike keys, reward"})
    assert ("set_contact_info", "tag-1", "+41 79", "Bike keys, reward", "a@b.c") in calls


def test_rename_keeps_type_and_image(client, calls):
    client.post("/devices/tag-1/rename", data={"name": " Car keys "})
    assert ("set_description", "tag-1", "Car keys", 4, "https://img", None) in calls


def test_delete_needs_the_exact_name(client, calls):
    device_store.mutate_device("tag-1", lambda e: e.update({"stats": {"locates": 3}}))
    resp = client.post("/devices/tag-1/delete", data={"confirm_name": "keys"})
    assert not any(c[0] == "delete_device" for c in calls)
    assert "exact name" in resp.text

    client.post("/devices/tag-1/delete", data={"confirm_name": "Keys"})
    assert ("delete_device", "tag-1") in calls
    assert "tag-1" not in device_store.load().get("devices", {})


def test_phones_are_refused(client, calls):
    resp = client.post("/devices/phone-1/lost-mode", data={"enabled": "1"})
    assert calls == []
    assert "Only trackers" in resp.text


def test_alert_only_for_lost_devices_with_a_new_fix(caplog):
    caplog.set_level(logging.WARNING, logger="webui.lost_mode")
    fix = {"latitude": 47.1, "longitude": 8.5, "time": 10, "is_own_report": False, "status": "CROWDSOURCED"}
    lost_mode.alert_if_found("Keys", False, [fix])
    lost_mode.alert_if_found("Keys", True, [{"latitude": None, "time": 5}])
    assert caplog.text == ""
    lost_mode.alert_if_found("Keys", True, [fix])
    assert "Lost device Keys has a new location" in caplog.text


def test_rotate_keys_route(client, calls, monkeypatch):
    from SpotApi.RotateBleDeviceKeys import rotate_ble_device_keys
    monkeypatch.setattr(rotate_ble_device_keys, "rotate_keys", lambda cid: calls.append(("rotate", cid)))
    resp = client.post("/devices/tag-1/rotate-keys")
    assert ("rotate", "tag-1") in calls
    assert "keys re-submitted" in resp.text


def test_rotate_request_reuses_secrets_and_derives_keys():
    from FMDNCrypto.key_derivation import FMDNOwnerOperations
    from ProtoDecoders import DeviceUpdate_pb2
    from SpotApi.RotateBleDeviceKeys.rotate_ble_device_keys import build_rotate_request

    reg = DeviceUpdate_pb2.DeviceRegistration()
    reg.encryptedUserSecrets.encryptedIdentityKey = b"eik"
    reg.encryptedUserSecrets.ownerKeyVersion = 2
    reg.encryptedUserSecrets.creationDate.seconds = 1
    reg.pairDate = 123
    identity_key = bytes(32)
    request = build_rotate_request("tag-1", reg, identity_key, now=999)

    keys = FMDNOwnerOperations()
    keys.generate_keys(identity_key)
    secrets = request.rotatedUserSecrets
    assert request.canonicId.id == "tag-1"
    assert secrets.encryptedUserSecrets.encryptedIdentityKey == b"eik"
    assert secrets.encryptedUserSecrets.ownerKeyVersion == 2
    assert secrets.encryptedUserSecrets.creationDate.seconds == 999
    assert secrets.pairDate == 123
    assert (secrets.ringKey, secrets.recoveryKey, secrets.unwantedTrackingKey) == (
        keys.ringing_key, keys.recovery_key, keys.tracking_key)


def test_ringing_volume_route(client, calls, monkeypatch):
    monkeypatch.setattr(update_ble_device, "set_ringing_volume", lambda *a: calls.append(("set_ringing_volume", *a)))
    client.post("/devices/tag-1/ringing-volume", data={"volume": "3"})
    assert ("set_ringing_volume", "tag-1", 3) in calls
