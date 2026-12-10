"""Tests for NovaApi/ExecuteAction/LocatePhone/phone_status.py and its
integration into the locate path (webui/deps.py's with_phone_status)."""

import binascii
import os

from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from NovaApi.ExecuteAction.LocatePhone import phone_status
from ProtoDecoders import DeviceUpdate_pb2
from webui import deps
from webui.forwarders.custom import build_context

KEY = bytes(range(16))


def _encrypt_fix(lat, lon, accuracy, key=KEY, iv=b"\x01" * 16):
    plain = DeviceUpdate_pb2.PhoneLocationPlaintext()
    plain.position.latitude = lat
    plain.position.longitude = lon
    plain.accuracyMeters = accuracy
    padder = padding.PKCS7(128).padder()
    padded = padder.update(plain.SerializeToString()) + padder.finalize()
    encryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
    return encryptor.update(padded) + encryptor.finalize(), iv


def _answer(battery=76, ssid=b'"HomeNet"', sim=b"Work", fix=(47.37, 8.54, 12.5), fix_time=1_800_000_000):
    update = DeviceUpdate_pb2.DeviceUpdate()
    hw = update.deviceMetadata.hardwareInfo
    if battery is not None:
        hw.battery.level = battery
    if ssid is not None:
        hw.wifi.ssid = ssid
    if sim is not None:
        hw.sim.displayName = sim
    if fix is not None:
        ciphertext, iv = _encrypt_fix(*fix)
        hw.encryptedLocation.encrypted.ciphertext = ciphertext
        hw.encryptedLocation.encrypted.iv = iv
        hw.encryptedLocation.time.seconds = fix_time
    return update


def test_request_addresses_the_phone_by_android_id_with_the_key():
    hex_payload = phone_status.create_phone_locate_request(1234567890123456789, "fcm-token", "req-1", KEY)
    request = DeviceUpdate_pb2.ExecuteActionRequest()
    request.ParseFromString(binascii.unhexlify(hex_payload))
    assert request.scope.type == DeviceUpdate_pb2.DeviceType.ANDROID_DEVICE
    assert request.scope.phone.androidId == 1234567890123456789
    assert not request.scope.HasField("device")
    assert request.action.phoneLocate.key == KEY
    assert [f.number for f, _ in request.action.ListFields()] == [4]
    assert request.requestMetadata.type == DeviceUpdate_pb2.DeviceType.ANDROID_DEVICE
    assert request.requestMetadata.requestUuid == "req-1"
    assert request.requestMetadata.gcmRegistrationId.id == "fcm-token"


def test_parse_reads_battery_wifi_sim_and_decrypts_the_fix():
    status = phone_status.parse_phone_status(_answer(), KEY)
    assert status["battery_pct"] == 76
    assert status["wifi_ssid"] == "HomeNet"  # Android's quotes stripped
    assert status["sim_name"] == "Work"
    assert status["location"] == {"latitude": 47.37, "longitude": 8.54, "accuracy": 12.5, "time": 1_800_000_000}


def test_parse_keeps_the_plain_values_when_the_fix_does_not_decrypt():
    status = phone_status.parse_phone_status(_answer(), os.urandom(16))
    assert status["location"] is None
    assert status["battery_pct"] == 76
    assert status["wifi_ssid"] == "HomeNet"


def test_parse_drops_placeholder_and_bad_values():
    status = phone_status.parse_phone_status(_answer(battery=150, ssid=b"<unknown ssid>", sim=b"\x00bad", fix=None), KEY)
    assert status == {"battery_pct": None, "wifi_ssid": None, "sim_name": None, "location": None}


def test_parse_of_a_tracker_style_answer_is_all_none():
    status = phone_status.parse_phone_status(DeviceUpdate_pb2.DeviceUpdate(), KEY)
    assert status == {"battery_pct": None, "wifi_ssid": None, "sim_name": None, "location": None}


def test_with_phone_status_puts_the_phone_fix_first_and_tags_every_location():
    tracker_fix = {"latitude": 1.0, "longitude": 2.0, "time": 100, "status": "LAST_KNOWN", "is_own_report": True}
    status = {"battery_pct": 50, "wifi_ssid": "HomeNet", "sim_name": None,
              "location": {"latitude": 47.0, "longitude": 8.0, "accuracy": 9.0, "time": 200}}
    merged = deps.with_phone_status([tracker_fix], status)
    assert [loc["status"] for loc in merged] == ["PHONE", "LAST_KNOWN"]
    assert merged[0]["latitude"] == 47.0 and merged[0]["accuracy"] == 9.0 and merged[0]["map_links"]
    assert all(loc["battery_pct"] == 50 and loc["wifi_ssid"] == "HomeNet" for loc in merged)


def test_with_phone_status_without_an_answer_changes_nothing():
    locations = [{"latitude": 1.0, "longitude": 2.0}]
    assert deps.with_phone_status(locations, None) is locations


def test_locate_asks_phones_only_and_only_when_requested(monkeypatch):
    calls = []
    monkeypatch.setattr(deps, "get_location_data_for_device", lambda *a: [{"latitude": 1.0, "longitude": 2.0}])
    monkeypatch.setattr(deps, "get_phone_status", lambda android_id, *a: calls.append(android_id) or {"battery_pct": 9})
    monkeypatch.setattr(deps, "fetch_device_details", lambda: [
        {"canonic_id": "phone", "is_phone": True, "android_id": 42},
        {"canonic_id": "tag", "is_phone": False, "android_id": None},
    ])

    assert deps._locate_with_phone_status("tag", "Tag", 5, True) == [{"latitude": 1.0, "longitude": 2.0}]
    assert deps._locate_with_phone_status("phone", "Phone", 5, False) == [{"latitude": 1.0, "longitude": 2.0}]
    assert deps._locate_with_phone_status("phone", "Phone", 5, True)[0]["battery_pct"] == 9
    assert calls == [42]


def test_scheduled_locate_is_advanced_only_for_an_advanced_endpoint():
    from webui import scheduler
    assert scheduler.wants_phone_status({"locate_mode": "advanced"}) is True
    assert scheduler.wants_phone_status({"locate_mode": "normal"}) is False
    assert scheduler.wants_phone_status({}) is False


def test_forwarding_context_offers_the_phone_values():
    ctx = build_context({}, {"battery_pct": 0, "wifi_ssid": "HomeNet"}, "Pixel")
    assert ctx["battery_pct"] == 0
    assert ctx["wifi_ssid"] == "HomeNet"
    assert ctx["sim_name"] == ""
    assert build_context({}, {}, "Tag")["battery_pct"] == ""


def test_endpoint_form_saves_only_an_advanced_request():
    from starlette.datastructures import FormData

    from webui.forwarders.settings_service import parse_endpoints_form

    def form(mode):
        return FormData([("ep_order", "0"), ("ep-0-url", "https://example.invalid/x"),
                         ("ep-0-cron", "*/5 * * * *"), ("ep-0-locate_mode", mode)])

    [advanced], _ = parse_endpoints_form(form("advanced"), [])
    [normal], _ = parse_endpoints_form(form("normal"), [])
    assert advanced["locate_mode"] == "advanced"
    assert "locate_mode" not in normal


def test_phone_without_canonic_id_gets_a_stable_hashed_id(monkeypatch):
    from ProtoDecoders.decoder import get_device_details

    cache = {}
    monkeypatch.setattr("Auth.token_cache.get_cached_value", lambda name: cache.get(name))
    monkeypatch.setattr("Auth.token_cache.set_cached_value", lambda name, value: cache.__setitem__(name, value))

    device_list = DeviceUpdate_pb2.DevicesList()
    phone = device_list.deviceMetadata.add()
    phone.identifierInformation.type = DeviceUpdate_pb2.IDENTIFIER_ANDROID
    phone.identifierInformation.phoneInformation.androidId = 1234567890123456789
    phone.userDefinedDeviceName = "Old phone"

    [first] = get_device_details(device_list)
    [again] = get_device_details(device_list)
    assert first["canonic_id"].startswith(phone_status.PHONE_ID_PREFIX)
    assert first["canonic_id"] == again["canonic_id"]
    assert "1234567890123456789" not in first["canonic_id"]
    assert first["android_id"] == 1234567890123456789


def test_locate_of_a_phone_only_device_uses_the_phone_answer(monkeypatch):
    phone_id = phone_status.PHONE_ID_PREFIX + "abc"
    monkeypatch.setattr(deps, "get_location_data_for_device", lambda *a: (_ for _ in ()).throw(AssertionError("tracker locate")))
    monkeypatch.setattr(deps, "fetch_device_details", lambda: [{"canonic_id": phone_id, "is_phone": True, "android_id": 7}])
    monkeypatch.setattr(deps, "get_phone_status", lambda android_id, *a: {
        "battery_pct": 40, "wifi_ssid": None, "sim_name": None,
        "location": {"latitude": 1.0, "longitude": 2.0, "accuracy": 5.0, "time": 50}})
    [fix] = deps._locate_with_phone_status(phone_id, "Old phone", 5, False)
    assert fix["status"] == "PHONE" and fix["battery_pct"] == 40


def test_ring_request_uses_phone_actions():
    for start, field in ((True, 1), (False, 5)):
        hex_payload = phone_status.create_phone_ring_request(42, "fcm", "req", start)
        request = DeviceUpdate_pb2.ExecuteActionRequest()
        request.ParseFromString(binascii.unhexlify(hex_payload))
        assert [f.number for f, _ in request.action.ListFields()] == [field]
        assert request.scope.phone.androidId == 42
