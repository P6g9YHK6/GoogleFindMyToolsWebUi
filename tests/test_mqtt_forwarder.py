"""The MQTT transport (webui/forwarders/mqtt.py), against a fake paho client."""

import json
import ssl
from types import SimpleNamespace

import pytest

from webui.forwarders import mqtt, policy

LOCATION = {"latitude": 48.85, "longitude": 2.35, "accuracy": 12, "time": 1723137600, "status": "CROWDSOURCED"}


class FakeInfo:
    def __init__(self, published=True):
        self.published = published

    def wait_for_publish(self, timeout=None):
        pass

    def is_published(self):
        return self.published


class FakeClient:
    """Records what forward_to_mqtt does with it; answers the connect with
    `connack` (a failing reason code means a refusal)."""

    instances: list["FakeClient"] = []
    connack = SimpleNamespace(is_failure=False)
    publish_ok = True
    answer_connect = True

    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.calls = []
        self.published = []
        self.on_connect = None
        FakeClient.instances.append(self)

    def username_pw_set(self, username, password):
        self.calls.append(("auth", username, password))

    def tls_set(self, **kwargs):
        self.calls.append(("tls", kwargs))

    def tls_insecure_set(self, value):
        self.calls.append(("tls_insecure", value))

    def connect(self, host, port, keepalive=60):
        self.calls.append(("connect", host, port))

    def loop_start(self):
        if self.answer_connect:
            self.on_connect(self, None, None, self.connack, None)

    def publish(self, topic, payload, qos=0, retain=False):
        self.published.append({"topic": topic, "payload": payload, "qos": qos, "retain": retain})
        return FakeInfo(self.publish_ok)

    def disconnect(self):
        self.calls.append(("disconnect",))

    def loop_stop(self):
        self.calls.append(("loop_stop",))


@pytest.fixture
def fake_paho(monkeypatch):
    FakeClient.instances = []
    FakeClient.connack = SimpleNamespace(is_failure=False)
    FakeClient.publish_ok = True
    FakeClient.answer_connect = True
    monkeypatch.setattr(mqtt.paho, "Client", FakeClient)
    monkeypatch.setattr(mqtt, "TIMEOUT_S", 0.01)
    return FakeClient


def _endpoint(url="mqtt://broker.local/gfmt/{{tracker_id}}/location", **extra):
    return {"transport": "mqtt", "url": url, "body_type": "json",
            "body": '{"lat": {{latitude}}, "lon": {{longitude}}}', **extra}


# --- parse_broker -----------------------------------------------------------

def test_parse_broker_defaults_ports_and_decodes_credentials():
    broker = mqtt.parse_broker("mqtt://me:p%40ss%3Aword@broker.local/gfmt/{{tracker_id}}")
    assert (broker.host, broker.port, broker.username, broker.password) == ("broker.local", 1883, "me", "p@ss:word")
    assert broker.topic_template == "gfmt/{{tracker_id}}"
    assert not broker.tls

    tls = mqtt.parse_broker("mqtts://broker.local/t")
    assert tls.port == 8883 and tls.tls
    assert mqtt.parse_broker("mqtt://broker.local:1999/t").port == 1999


@pytest.mark.parametrize("url", [
    "http://broker.local/t", "mqtt:///t", "mqtt://broker.local", "mqtt://broker.local/a/+/b", "mqtt://broker.local/a?b", "mqtt://broker.local/a#", "mqtt://b:notaport/t",
])
def test_parse_broker_rejects(url):
    with pytest.raises(ValueError):
        mqtt.parse_broker(url)


def test_display_url_masks_the_password():
    broker = mqtt.parse_broker("mqtt://me:secret@broker.local/t")
    assert broker.display_url() == "mqtt://me:****@broker.local:1883/t"
    assert "secret" not in broker.display_url("other")


@pytest.mark.parametrize("topic", ["", "a/+/b", "a/#"])
def test_render_topic_rejects_empty_and_wildcards(topic):
    with pytest.raises(ValueError):
        mqtt.render_topic(topic, {})


# --- forward_to_mqtt --------------------------------------------------------

def test_publishes_the_rendered_payload_to_the_rendered_topic(fake_paho):
    response = {}
    ok = mqtt.forward_to_mqtt(_endpoint(), LOCATION, "Keys", tracker_id="abc", response_out=response)

    assert ok is True
    client = fake_paho.instances[0]
    assert ("connect", "broker.local", 1883) in client.calls
    [message] = client.published
    assert message["topic"] == "gfmt/abc/location"
    assert json.loads(message["payload"]) == {"lat": 48.85, "lon": 2.35}
    assert (message["qos"], message["retain"]) == (1, True)
    assert client.calls[-2:] == [("disconnect",), ("loop_stop",)]
    assert response["status_code"] == "PUBACK"
    assert response["body"].startswith("gfmt/abc/location (")


def test_options_qos_retain_client_id_credentials(fake_paho):
    endpoint = _endpoint("mqtt://me:pw@broker.local/t", mqtt_qos=0, mqtt_retain=False, mqtt_client_id="mine")
    response = {}
    mqtt.forward_to_mqtt(endpoint, LOCATION, response_out=response)

    client = fake_paho.instances[0]
    assert client.kwargs["client_id"] == "mine"
    assert ("auth", "me", "pw") in client.calls
    assert (client.published[0]["qos"], client.published[0]["retain"]) == (0, False)
    assert response["status_code"] == "sent (qos 0)"


def test_random_client_id_by_default(fake_paho):
    mqtt.forward_to_mqtt(_endpoint(), LOCATION)
    assert fake_paho.instances[0].kwargs["client_id"].startswith("gfmt-")


def test_mqtts_uses_tls_and_can_skip_the_certificate_check(fake_paho):
    mqtt.forward_to_mqtt(_endpoint("mqtts://broker.local/t"), LOCATION)
    assert ("tls", {}) in fake_paho.instances[0].calls

    mqtt.forward_to_mqtt(_endpoint("mqtts://broker.local/t", mqtt_insecure=True), LOCATION)
    calls = fake_paho.instances[1].calls
    assert ("tls", {"cert_reqs": ssl.CERT_NONE}) in calls
    assert ("tls_insecure", True) in calls


def test_refused_connection_raises_and_still_disconnects(fake_paho):
    fake_paho.connack = SimpleNamespace(is_failure=True, __str__=lambda self: "Not authorized")
    with pytest.raises(ConnectionRefusedError):
        mqtt.forward_to_mqtt(_endpoint(), LOCATION)
    assert fake_paho.instances[0].published == []
    assert ("disconnect",) in fake_paho.instances[0].calls


def test_no_connack_times_out(fake_paho):
    fake_paho.answer_connect = False
    with pytest.raises(TimeoutError):
        mqtt.forward_to_mqtt(_endpoint(), LOCATION)


def test_unacknowledged_publish_raises(fake_paho):
    fake_paho.publish_ok = False
    with pytest.raises(TimeoutError):
        mqtt.forward_to_mqtt(_endpoint(), LOCATION)


def test_nothing_to_send(fake_paho):
    assert mqtt.forward_to_mqtt(_endpoint(), {"latitude": None}) is False
    assert mqtt.forward_to_mqtt(_endpoint(url=""), LOCATION) is False
    assert fake_paho.instances == []


def test_demo_mode_sends_nothing(fake_paho, monkeypatch):
    monkeypatch.setattr(mqtt.demo_mode, "is_demo_mode", lambda: True)
    assert mqtt.forward_to_mqtt(_endpoint(), LOCATION) is True
    assert fake_paho.instances == []


# --- policy: dispatch and what the logs show --------------------------------

def test_dispatch_picks_the_transport(fake_paho, monkeypatch):
    http_calls = []
    monkeypatch.setattr(policy, "forward_to_custom", lambda *a, **k: http_calls.append(a) or True)

    assert policy._dispatch_forward(_endpoint(), LOCATION) == "ok"
    assert len(fake_paho.instances) == 1 and http_calls == []

    assert policy._dispatch_forward({"transport": "http", "url": "http://x/"}, LOCATION) == "ok"
    assert len(http_calls) == 1


def test_dispatch_error_is_recorded_like_http(fake_paho):
    fake_paho.connack = SimpleNamespace(is_failure=True, __str__=lambda self: "Bad user name or password")
    assert policy._dispatch_forward(_endpoint(), LOCATION).startswith("error: MQTT broker refused")


def test_log_targets_never_show_the_password():
    endpoint = _endpoint("mqtt://me:hunter2@broker.local/gfmt/{{tracker_id}}", alias="HA")
    assert policy._endpoint_target(endpoint) == "HA (PUBLISH mqtt://broker.local:1883/gfmt/{{tracker_id}})"
    assert policy._redacted_endpoint_target(endpoint) == "HA (PUBLISH mqtt://broker.local:1883/...)"
    assert policy._endpoint_target(_endpoint("nonsense")) == "PUBLISH (invalid mqtt url)"


def test_url_origin_drops_credentials():
    from webui.url_redact import url_origin

    assert url_origin("https://user:pw@example.com:8443/a?b") == "https://example.com:8443"
    assert url_origin("mqtt://me:pw@broker.local/t") == "mqtt://broker.local"
    assert url_origin("not a url") is None


def test_debug_export_redacts_mqtt_urls():
    from webui.routers.debug_export import _redact_urls

    assert _redact_urls("sent to mqtt://me:pw@broker.local/gfmt/x") == "sent to mqtt://broker.local/...(redacted)"


# --- the freshness variable -------------------------------------------------

def test_freshness_variable(monkeypatch):
    from webui.forwarders import custom, latest_values_store

    monkeypatch.setattr(custom.time, "time", lambda: 1_000_000)
    monkeypatch.setattr(latest_values_store, "get_device_staleness", lambda cid: {"threshold_s": 600})

    assert custom.build_context({}, {"time": 1_000_000 - 60}, "", tracker_id="t")["freshness"] == "fresh"
    assert custom.build_context({}, {"time": 1_000_000 - 601}, "", tracker_id="t")["freshness"] == "stale"
    assert custom.build_context({}, {}, "", tracker_id="t")["freshness"] == "unknown"
    # No device: the Devices page's default 24h threshold.
    assert custom.build_context({}, {"time": 1_000_000 - 3600}, "")["freshness"] == "fresh"
