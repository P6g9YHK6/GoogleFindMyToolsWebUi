import binascii
import logging

from NovaApi.ExecuteAction import sent_requests
from ProtoDecoders import DeviceUpdate_pb2
from webui import push_watch


def _push(request_uuid, started=None, other=None, name="Keys"):
    update = DeviceUpdate_pb2.DeviceUpdate()
    update.fcmMetadata.requestUuid = request_uuid
    update.deviceMetadata.userDefinedDeviceName = name
    info = update.deviceMetadata.information.locationInformation
    for target, fields in ((info.soundStarted, started), (info.soundStoppedOrFailed, other)):
        for field in fields or ():
            setattr(target, field, b"\x01" if field != "executed" else b"")
    return binascii.hexlify(update.SerializeToString()).decode()


def test_sound_outcomes():
    def outcome(kind, started=None, other=None):
        update = DeviceUpdate_pb2.DeviceUpdate()
        update.ParseFromString(binascii.unhexlify(_push("x", started, other)))
        return push_watch.sound_outcome(kind, update.deviceMetadata.information.locationInformation)

    assert outcome("sound_start", started=["accepted"]) is None
    assert outcome("sound_start", started=["accepted", "executed"]) == "ringing"
    assert outcome("sound_start", other=["failure"]) == "not_ringing"
    assert outcome("sound_stop", other=["executed"]) == "stopped"  # executed is empty bytes on a stop


def test_own_sound_ack_is_logged_and_broadcast(monkeypatch, caplog):
    sent = []
    monkeypatch.setattr(push_watch, "_broadcast", sent.append)
    caplog.set_level(logging.INFO, logger="webui.push_watch")
    sent_requests.note("req-start", "sound_start", "dev-1", "House Keys")

    push_watch.handle(_push("req-start", started=["accepted"]))
    assert sent == []
    push_watch.handle(_push("req-start", started=["accepted", "executed"]))
    assert sent == [{"type": "sound_status", "canonic_id": "dev-1", "state": "ringing"}]
    assert "House Keys started ringing" in caplog.text


def test_unsolicited_push_is_logged_once_per_device(monkeypatch, caplog):
    monkeypatch.setattr(push_watch, "_last_unsolicited", {})
    caplog.set_level(logging.INFO, logger="webui.push_watch")
    push_watch.handle(_push("someone-else-1", name="Wallet"))
    push_watch.handle(_push("someone-else-2", name="Wallet"))
    assert caplog.text.count("didn't send") == 1
