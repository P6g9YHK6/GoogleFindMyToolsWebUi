import logging

import pytest
from cryptography.exceptions import InvalidTag

from webui import crypto_status, deps


@pytest.mark.parametrize("error,state", [
    (InvalidTag(), crypto_status.DECRYPT_FAILED),
    (Exception("Failed to decrypt E2EE data. This tracker was encrypted with owner key version 1, "
               "but the current owner key version is 2."), crypto_status.TRACKER_KEY_OUTDATED),
    (Exception("Failed to decrypt identity key encrypted with owner key version 2, current owner key "
               "version is 1."), crypto_status.OWNER_KEY_UNAVAILABLE),
    (Exception("Your encrypted data is locked on this device"), crypto_status.SHARED_KEY_MISSING),
    (TimeoutError("timed out"), None),
    (ConnectionError("reset by peer"), None),
])
def test_classify(error, state):
    assert crypto_status.classify(error) == state


def test_warns_once_when_a_device_breaks_and_notes_recovery(client, caplog):
    caplog.set_level(logging.INFO, logger="webui.crypto_status")
    crypto_status.record_ok("dev-1", "Tag")
    crypto_status.record_failure("dev-1", "Tag", InvalidTag())
    crypto_status.record_failure("dev-1", "Tag", InvalidTag())
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1 and "Decrypt failed" in warnings[0].getMessage()
    assert crypto_status.chip("dev-1")["label"] == "Decrypt failed"

    crypto_status.record_ok("dev-1", "Tag")
    assert crypto_status.chip("dev-1") is None
    assert any("works again" in r.getMessage() for r in caplog.records)


def test_non_crypto_failures_leave_the_status_alone(client):
    crypto_status.record_failure("dev-2", "Tag", TimeoutError("timed out"))
    assert crypto_status.get("dev-2") is None


async def test_locate_records_the_outcome(client, monkeypatch):
    def broken(*_args):
        raise InvalidTag()

    monkeypatch.setattr(deps, "_locate_with_phone_status", broken)
    with pytest.raises(InvalidTag):
        await deps.locate_device("dev-3", "Tag")
    assert crypto_status.get("dev-3")["state"] == crypto_status.DECRYPT_FAILED

    monkeypatch.setattr(deps, "_locate_with_phone_status", lambda *_a: [{"latitude": 1.0, "longitude": 2.0}])
    await deps.locate_device("dev-3", "Tag")
    assert crypto_status.get("dev-3")["state"] == crypto_status.OK


def test_devices_page_shows_the_chip(client):
    from tests.conftest import FAKE_CANONIC_ID
    crypto_status.record_failure(FAKE_CANONIC_ID, "Tag", InvalidTag())
    assert "Decrypt failed" in client.get("/devices/table").text
