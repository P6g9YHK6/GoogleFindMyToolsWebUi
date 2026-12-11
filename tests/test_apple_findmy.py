from datetime import UTC, datetime

import pytest
from findmy import KeyPair

from Auth import token_cache
from webui import apple_findmy, deps


@pytest.fixture(autouse=True)
def clean_keys():
    for device_id in apple_findmy.all_keys():
        apple_findmy.remove_key(device_id)
    yield


def test_keys_round_trip_and_apple_only_tags_are_listed():
    key = KeyPair.new()
    apple_findmy.set_key("google-canonic-1", key.private_key_b64)
    tag_id = apple_findmy.add_apple_only_tag("Bike", KeyPair.new().private_key_b64)

    assert apple_findmy.get_key("google-canonic-1")["hashed_adv_key_b64"] == key.hashed_adv_key_b64
    assert tag_id.startswith(apple_findmy.APPLE_ID_PREFIX)
    [extra] = apple_findmy.extra_device_details()
    assert extra["canonic_id"] == tag_id and extra["name"] == "Bike" and extra["networks"] == ["apple"]


def test_invalid_key_is_refused():
    with pytest.raises(Exception):
        apple_findmy.set_key("x", "not a key")


def test_clearing_google_credentials_keeps_apple_keys():
    apple_findmy.set_key("dev-1", KeyPair.new().private_key_b64)
    token_cache.set_cached_value("aas_token", "secret")
    token_cache.clear_all_cached_values()
    assert token_cache.get_cached_value("aas_token") is None
    assert apple_findmy.get_key("dev-1") is not None


class _Report:
    latitude, longitude, horizontal_accuracy = 47.1, 8.5, 25
    timestamp = datetime(2026, 12, 1, tzinfo=UTC)


async def test_locate_merges_the_apple_report(monkeypatch):
    apple_report = apple_findmy._to_location(_Report())
    monkeypatch.setattr(apple_findmy, "fetch_location", lambda device_id: _async(apple_report))
    monkeypatch.setattr(deps, "_locate_with_phone_status",
                        lambda *a: [{"latitude": 1.0, "longitude": 2.0, "time": 1, "status": "LAST_KNOWN"}])

    locations = await deps.locate_device("dev-merge", "Tag")
    assert [loc["status"] for loc in locations] == ["APPLE", "LAST_KNOWN"]
    assert locations[0]["source"] == "apple" and locations[0]["accuracy"] == 25

    google_calls = []
    monkeypatch.setattr(deps, "_locate_with_phone_status", lambda *a: google_calls.append(a) or [])
    only = await deps.locate_device(apple_findmy.APPLE_ID_PREFIX + "abc", "Apple tag")
    assert google_calls == [] and only[0]["status"] == "APPLE"


async def test_an_apple_failure_keeps_the_google_result(monkeypatch):
    async def boom(device_id):
        raise RuntimeError("apple down")

    monkeypatch.setattr(apple_findmy, "fetch_location", boom)
    monkeypatch.setattr(deps, "_locate_with_phone_status", lambda *a: [{"latitude": 1.0, "longitude": 2.0, "time": 1}])
    assert len(await deps.locate_device("dev-fail", "Tag")) == 1


async def _async(value):
    return value


def test_link_key_from_the_manage_section(client):
    from tests.conftest import FAKE_CANONIC_ID
    resp = client.post(f"/devices/{FAKE_CANONIC_ID}/apple-key", data={"private_key": KeyPair.new().private_key_b64})
    assert "Apple Find My key linked" in resp.text
    assert "Google + Apple" in resp.text
    resp = client.post(f"/devices/{FAKE_CANONIC_ID}/apple-key/remove")
    assert apple_findmy.get_key(FAKE_CANONIC_ID) is None


def test_account_card_signed_out(client):
    assert "Sign in to Apple" in client.get("/apple/account").text


def test_registration_key_waits_until_linked(client):
    adv_hex = apple_findmy.create_pending_for_registration("AB" * 20, "Dual tag")
    assert len(bytes.fromhex(adv_hex)) == 28
    [pending] = apple_findmy.pending_keys()
    assert pending["eid_hex"] == "ab" * 20 and pending["name"] == "Dual tag"

    from tests.conftest import FAKE_CANONIC_ID
    resp = client.post(f"/devices/{FAKE_CANONIC_ID}/apple-key/link-registration", data={"eid_hex": "ab" * 20})
    assert "linked from the registration" in resp.text
    assert apple_findmy.pending_keys() == []
    assert apple_findmy.get_key(FAKE_CANONIC_ID)["name"] == "Dual tag"


def test_build_config_carries_the_apple_key(tmp_path):
    from webui import firmware_build
    (tmp_path / "main").mkdir()
    firmware_build._write_build_config(tmp_path, "esp32", "aa" * 20, "Tag", 20, 9, True, 1, None, "BC" * 28)
    assert '#define GFMT_APPLE_ADV_KEY "' + "bc" * 28 + '"' in (tmp_path / "main" / "build_config.h").read_text()
    firmware_build._write_build_config(tmp_path, "esp32", "aa" * 20, "Tag", 20, 9, True, 1, None, "zz")
    assert "GFMT_APPLE_ADV_KEY" not in (tmp_path / "main" / "build_config.h").read_text()
