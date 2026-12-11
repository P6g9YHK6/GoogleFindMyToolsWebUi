from tests.conftest import FAKE_CANONIC_ID
from webui.routers import sound


def test_sound_start(client):
    resp = client.post(f"/devices/{FAKE_CANONIC_ID}/sound/start")
    assert resp.status_code == 200
    assert 'action-status--ok' in resp.text
    assert 'i-check' in resp.text


def test_sound_stop(client):
    resp = client.post(f"/devices/{FAKE_CANONIC_ID}/sound/stop")
    assert resp.status_code == 200
    assert 'action-status--ok' in resp.text


def test_sound_invalid_action_is_rejected(client):
    resp = client.post(f"/devices/{FAKE_CANONIC_ID}/sound/dance")
    assert resp.status_code == 400


def test_sound_failure_renders_a_warning_glyph_instead_of_a_bare_500(client, monkeypatch):
    """Used to just hand back whatever set_sound() raised as an unhandled
    500 (or, before that, dump its raw JSON return value into the button's
    own label - see webui/routers/sound.py) - a failure now renders the
    same status slot Play sound/Stop sound already swap into, just in its
    error state, with the real reason in the tooltip."""
    async def failing_set_sound(canonic_id, should_start, name=None, component=0):
        raise RuntimeError("FCM token missing")

    monkeypatch.setattr(sound, "set_sound", failing_set_sound)

    resp = client.post(f"/devices/{FAKE_CANONIC_ID}/sound/start")
    assert resp.status_code == 200
    assert 'action-status--error' in resp.text
    assert 'title="FCM token missing"' in resp.text


def test_sound_request_can_ring_one_part():
    import binascii

    from NovaApi.ExecuteAction.PlaySound.sound_request import create_sound_request
    from ProtoDecoders import DeviceUpdate_pb2

    request = DeviceUpdate_pb2.ExecuteActionRequest()
    request.ParseFromString(binascii.unhexlify(create_sound_request(True, "buds", "fcm", "req", 2)))
    assert request.action.startSound.component == DeviceUpdate_pb2.DEVICE_COMPONENT_LEFT


def test_sound_route_passes_the_part(client, monkeypatch):
    from webui.routers import sound
    calls = []

    async def fake(canonic_id, should_start, name=None, component=0):
        calls.append((canonic_id, should_start, component))

    monkeypatch.setattr(sound, "set_sound", fake)
    client.post("/devices/buds/sound/start?component=2")
    client.post("/devices/buds/sound/stop?component=9")
    assert calls == [("buds", True, 2), ("buds", False, 0)]
