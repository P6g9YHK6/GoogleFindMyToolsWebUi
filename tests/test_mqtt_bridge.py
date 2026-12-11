"""Home Assistant over MQTT (webui/mqtt_bridge.py), against a fake paho client."""

import asyncio
import json
from types import SimpleNamespace

import pytest

from webui import mqtt_bridge
from webui.forwarders import config_store

OK = SimpleNamespace(is_failure=False)
HA_URL = "mqtt://me:pw@broker.local/gfmt/{{tracker_id}}/location"


class FakeInfo:
    def wait_for_publish(self, timeout=None):
        pass


class FakeClient:
    def __init__(self, broker, client_id, insecure):
        self.broker = broker
        self.client_id = client_id
        self.insecure = insecure
        self.will = None
        self.published = []
        self.subscribed = []
        self.disconnected = False

    def will_set(self, topic, payload, qos=0, retain=False):
        self.will = (topic, payload, retain)

    def reconnect_delay_set(self, *a):
        pass

    def connect_async(self, host, port, keepalive=60):
        pass

    def loop_start(self):
        self.on_connect(self, None, None, OK, None)

    def loop_stop(self):
        pass

    def disconnect(self):
        self.disconnected = True

    def subscribe(self, topic, qos=0):
        self.subscribed.append(topic)

    def publish(self, topic, payload, qos=0, retain=False):
        self.published.append((topic, payload, retain))
        return FakeInfo()

    def last(self, topic):
        payloads = [p for t, p, _ in self.published if t == topic]
        return payloads[-1] if payloads else None


@pytest.fixture
def bridge(monkeypatch, tmp_path):
    from webui import config

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DEVICES_PATH", tmp_path / "devices.yaml")
    clients: list[FakeClient] = []

    def make_client(broker, client_id, insecure=False):
        clients.append(FakeClient(broker, client_id, insecure))
        return clients[-1]

    class SyncThread:
        def __init__(self, target, args=(), daemon=None):
            self.target, self.args = target, args

        def start(self):
            self.target(*self.args)

    monkeypatch.setattr(mqtt_bridge, "make_client", make_client)
    monkeypatch.setattr(mqtt_bridge.threading, "Thread", SyncThread)
    monkeypatch.setattr(mqtt_bridge, "account_status", lambda: {"state": "ok"})
    monkeypatch.setattr(mqtt_bridge, "_loop", asyncio.new_event_loop())
    yield clients
    mqtt_bridge._connections.clear()
    mqtt_bridge._loop.close()
    mqtt_bridge._loop = None


def _device(canonic_id, endpoints, **extra):
    config_store.set_device_config(canonic_id, {"display_name": canonic_id.title(), "endpoints": endpoints, **extra})


def _ha(url=HA_URL, **extra):
    return {"transport": "mqtt", "url": url, "ha_discovery": True, "cron": "*/5 * * * *", **extra}


def test_tracker_discovery_payload():
    tracker = mqtt_bridge.Tracker("abc", 0, "abc", "Keys", "gfmt/abc/location", False, "Chipolo", "ONE")
    doc = mqtt_bridge.tracker_discovery(tracker)

    assert doc["device"] == {"identifiers": ["gfmt_abc"], "name": "Keys", "via_device": "gfmt",
                             "manufacturer": "Chipolo", "model": "ONE"}
    assert doc["availability_topic"] == "gfmt/status"
    components = doc["components"]
    assert components["tracker"]["platform"] == "device_tracker"
    assert components["tracker"]["json_attributes_topic"] == "gfmt/abc/location"
    assert "state_topic" not in components["tracker"]
    assert "battery" not in components
    assert components["locate_now"]["command_topic"] == "gfmt/abc/locate_now"
    assert {c["unique_id"] for c in components.values()} == {f"gfmt_abc_{k}" for k in components}

    phone = mqtt_bridge.tracker_discovery(tracker.__class__(**{**tracker.__dict__, "is_phone": True}))
    assert phone["components"]["battery"]["device_class"] == "battery"


def test_node_id_is_topic_safe():
    assert mqtt_bridge.node_id_for("android-12/3+4#5 x") == "android-12_3_4_5_x"


def test_sync_connects_once_per_broker_and_announces_everything(bridge):
    _device("abc", [_ha(), {"transport": "http", "url": "http://x/", "cron": "*/5 * * * *"}],
            device_meta={"manufacturer": "Chipolo"})
    _device("def", [_ha()])
    _device("ghi", [_ha("mqtt://other.local/t/{{tracker_id}}")])
    _device("jkl", [_ha(ha_discovery=False)])

    mqtt_bridge.sync()

    assert len(bridge) == 2
    main = next(c for c in bridge if c.broker.host == "broker.local")
    assert main.will == ("gfmt/status", "offline", True)
    assert main.last("gfmt/status") == "online"
    assert json.loads(main.last("homeassistant/device/gfmt/config"))["device"]["identifiers"] == ["gfmt"]
    abc = json.loads(main.last("homeassistant/device/gfmt_abc/config"))
    assert abc["components"]["tracker"]["json_attributes_topic"] == "gfmt/abc/location"
    assert abc["device"]["manufacturer"] == "Chipolo"
    assert main.last("homeassistant/device/gfmt_def/config")
    assert main.last("homeassistant/device/gfmt_jkl/config") is None
    assert sorted(main.subscribed) == ["gfmt/+/locate_now", "gfmt/+/play_sound", "gfmt/+/stop_sound"]
    assert json.loads(main.last("gfmt/account")) == {"state": "ok"}


def test_sync_removes_a_tracker_and_drops_an_unused_broker(bridge):
    _device("abc", [_ha()])
    _device("def", [_ha()])
    mqtt_bridge.sync()
    [client] = bridge

    _device("def", [])
    mqtt_bridge.sync()
    assert client.last("homeassistant/device/gfmt_def/config") == ""
    assert client.last("homeassistant/device/gfmt_abc/config")

    _device("abc", [])
    mqtt_bridge.sync()
    assert client.last("homeassistant/device/gfmt_abc/config") == ""
    assert client.last("gfmt/status") == "offline"
    assert client.disconnected
    assert mqtt_bridge._connections == {}


def test_sync_skips_a_bad_url_and_is_a_noop_before_start(bridge, monkeypatch):
    _device("abc", [_ha("mqtt://broker.local/a/+/b")])
    mqtt_bridge.sync()
    assert bridge == []

    _device("abc", [_ha()])
    monkeypatch.setattr(mqtt_bridge, "_loop", None)
    mqtt_bridge.sync()
    assert bridge == []
    mqtt_bridge._loop = asyncio.new_event_loop()


def _message(topic, retain=False):
    return SimpleNamespace(topic=topic, retain=retain, payload=b"PRESS")


async def test_commands_run_on_the_app_loop(bridge, monkeypatch):
    calls = []

    async def forward_now(canonic_id, index):
        calls.append(("locate", canonic_id, index))
        return {}

    async def set_sound(canonic_id, start, name=None, component=0):
        calls.append(("sound", canonic_id, start))

    monkeypatch.setattr(mqtt_bridge.scheduler, "forward_now", forward_now)
    monkeypatch.setattr(mqtt_bridge, "set_sound", set_sound)
    monkeypatch.setattr(mqtt_bridge, "_loop", asyncio.get_running_loop())
    _device("abc", [{"transport": "http", "url": "http://x/", "cron": "*/5 * * * *"}, _ha()])
    mqtt_bridge.sync()
    [client] = bridge

    for topic in ("gfmt/abc/locate_now", "gfmt/abc/play_sound", "gfmt/abc/stop_sound"):
        client.on_message(client, None, _message(topic))
    client.on_message(client, None, _message("gfmt/abc/play_sound", retain=True))
    client.on_message(client, None, _message("gfmt/nope/play_sound"))
    client.on_message(client, None, _message("gfmt/abc/wipe"))
    for _ in range(5):
        await asyncio.sleep(0)

    assert calls == [("locate", "abc", 1), ("sound", "abc", True), ("sound", "abc", False)]
    mqtt_bridge._loop = asyncio.new_event_loop()


def test_account_status_is_only_republished_when_it_changes(bridge, monkeypatch):
    _device("abc", [_ha()])
    mqtt_bridge.sync()
    [client] = bridge
    connection = next(iter(mqtt_bridge._connections.values()))

    connection.publish_account()
    assert [t for t, _, _ in client.published].count("gfmt/account") == 1

    monkeypatch.setattr(mqtt_bridge, "account_status", lambda: {"state": "needs_sign_in"})
    connection.publish_account()
    assert json.loads(client.last("gfmt/account")) == {"state": "needs_sign_in"}


def test_account_status_values(monkeypatch):
    monkeypatch.setattr(mqtt_bridge.auth_state, "is_logged_in", lambda: True)
    monkeypatch.setattr(mqtt_bridge.auth_state, "auth_store_ok", lambda: True)
    monkeypatch.setattr(mqtt_bridge, "get_cached_value", lambda key: None)
    assert mqtt_bridge.account_status()["state"] == "needs_e2ee_confirmation"

    monkeypatch.setattr(mqtt_bridge, "get_cached_value", lambda key: "k")
    assert mqtt_bridge.account_status()["state"] == "ok"

    monkeypatch.setattr(mqtt_bridge.auth_state, "is_logged_in", lambda: False)
    assert mqtt_bridge.account_status()["needs_sign_in"] is True
