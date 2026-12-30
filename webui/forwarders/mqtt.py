"""The MQTT transport: publishes one templated payload per fix to a broker
given as the endpoint's own URL, mqtt://user:pass@host:1883/<topic> (or
mqtts:// for TLS). Same {{variable}} templating, gates and logging as the
HTTP transport in custom.py; only the sending differs. One short connection
per publish, like one httpx request per send there - cron-driven sends are
rare enough that a long-lived connection isn't worth it here (the Home
Assistant buttons keep their own, see webui/mqtt_bridge.py)."""

import logging
import secrets
import ssl
import threading
from dataclasses import dataclass
from urllib.parse import unquote, urlsplit

import paho.mqtt.client as paho

from webui import demo_mode
from webui.forwarders.custom import _render, build_context

logger = logging.getLogger("webui.forwarders.mqtt")

TIMEOUT_S = 10
SCHEMES = ("mqtt", "mqtts")
DEFAULT_PORTS = {"mqtt": 1883, "mqtts": 8883}
DEFAULT_QOS = 1
PASSWORD_MASK = "****"


@dataclass(frozen=True)
class Broker:
    scheme: str
    host: str
    port: int
    username: str | None
    password: str | None
    topic_template: str

    @property
    def tls(self) -> bool:
        return self.scheme == "mqtts"

    def display_url(self, topic: str | None = None) -> str:
        """The URL with the password masked, for previews and logs."""
        auth = ""
        if self.username:
            auth = self.username + (f":{PASSWORD_MASK}" if self.password else "") + "@"
        return f"{self.scheme}://{auth}{self.host}:{self.port}/{self.topic_template if topic is None else topic}"


def is_mqtt_url(url: str) -> bool:
    return urlsplit((url or "").strip()).scheme.lower() in SCHEMES


def parse_broker(url: str) -> Broker:
    """Raises ValueError for anything that isn't a usable mqtt(s):// URL.
    The topic is the path, percent-decoded, so a {{variable}} in it survives
    as typed; credentials are percent-decoded too (a password with an @ in
    it has to be written %40, as in any URL)."""
    url = (url or "").strip()
    parts = urlsplit(url)
    scheme = parts.scheme.lower()
    if scheme not in SCHEMES:
        raise ValueError("an MQTT endpoint's URL must start with mqtt:// or mqtts://")
    if not parts.hostname:
        raise ValueError("the MQTT URL has no broker host")
    if "?" in url or "#" in url:
        # A literal ? or # can't be part of the topic here: # is a wildcard,
        # and both would be split off the path silently otherwise.
        raise ValueError("the MQTT topic can't contain a wildcard (+ or #) or a ?")
    try:
        port = parts.port or DEFAULT_PORTS[scheme]
    except ValueError as e:
        raise ValueError(f"the MQTT URL's port is invalid ({e})") from None
    topic_template = unquote(parts.path.lstrip("/"))
    if not topic_template:
        raise ValueError("the MQTT URL has no topic: add it as the path, e.g. mqtt://host:1883/gfmt/{{tracker_id}}")
    if "+" in topic_template:
        raise ValueError("the MQTT topic can't contain a wildcard (+ or #)")
    return Broker(
        scheme=scheme,
        host=parts.hostname,
        port=port,
        username=unquote(parts.username) if parts.username else None,
        password=unquote(parts.password) if parts.password is not None else None,
        topic_template=topic_template,
    )


def render_topic(topic_template: str, ctx: dict) -> str:
    topic = _render(topic_template, ctx)
    if not topic:
        raise ValueError("the MQTT topic is empty")
    if "+" in topic or "#" in topic or "\x00" in topic:
        raise ValueError(f"the MQTT topic {topic!r} contains a wildcard (+ or #)")
    return topic


def qos_of(endpoint_cfg: dict) -> int:
    qos = endpoint_cfg.get("mqtt_qos", DEFAULT_QOS)
    return qos if qos in (0, 1, 2) else DEFAULT_QOS


def retain_of(endpoint_cfg: dict) -> bool:
    return endpoint_cfg.get("mqtt_retain", True) is not False


def make_client(broker: Broker, client_id: str, insecure: bool = False) -> paho.Client:
    """A configured, not yet connected client. Shared with webui/mqtt_bridge.py."""
    client = paho.Client(
        callback_api_version=paho.CallbackAPIVersion.VERSION2,
        client_id=client_id or f"gfmt-{secrets.token_hex(4)}",
        protocol=paho.MQTTv311,
    )
    if broker.username:
        client.username_pw_set(broker.username, broker.password)
    if broker.tls:
        if insecure:
            client.tls_set(cert_reqs=ssl.CERT_NONE)
            client.tls_insecure_set(True)
        else:
            client.tls_set()
    return client


def _connect(client: paho.Client, broker: Broker) -> None:
    """Connects and waits for the broker's CONNACK, raising on a refusal
    (bad credentials, ...) instead of paho's default of silently retrying."""
    connected = threading.Event()
    refused: list[str] = []

    def on_connect(_client, _userdata, _flags, reason_code, _properties):
        if reason_code.is_failure:
            refused.append(str(reason_code))
        connected.set()

    client.on_connect = on_connect
    client.connect(broker.host, broker.port, keepalive=30)
    client.loop_start()
    if not connected.wait(TIMEOUT_S):
        raise TimeoutError(f"no answer from the MQTT broker at {broker.host}:{broker.port}")
    if refused:
        raise ConnectionRefusedError(f"MQTT broker refused the connection: {refused[0]}")


def forward_to_mqtt(
    endpoint_cfg: dict, location: dict, device_name: str = "", device_alias: str | None = None,
    tracker_id: str = "", device_meta: dict | None = None, response_out: dict | None = None,
) -> bool:
    """Same contract as custom.forward_to_custom: False when there was
    nothing to send, True once the broker has the message (PUBACK for QoS
    1/2, written to the socket for QoS 0), raises on any failure."""
    if location.get("latitude") is None:
        return False
    url = (endpoint_cfg.get("url") or "").strip()
    if not url:
        return False
    if demo_mode.is_demo_mode():
        return True

    broker = parse_broker(url)
    ctx = build_context(endpoint_cfg, location, device_name, device_alias, tracker_id, device_meta)
    topic = render_topic(broker.topic_template, ctx)
    body_type = endpoint_cfg.get("body_type") or "none"
    payload = (_render(endpoint_cfg.get("body") or "", ctx, "json" if body_type == "json" else "text",
                       endpoint_cfg.get("variables") or {}) if body_type != "none" else "")
    qos = qos_of(endpoint_cfg)
    retain = retain_of(endpoint_cfg)

    client = make_client(broker, endpoint_cfg.get("mqtt_client_id") or "", bool(endpoint_cfg.get("mqtt_insecure")))
    try:
        _connect(client, broker)
        info = client.publish(topic, payload.encode("utf-8"), qos=qos, retain=retain)
        info.wait_for_publish(TIMEOUT_S)
        if not info.is_published():
            raise TimeoutError(f"the MQTT broker didn't acknowledge the publish to {topic} in {TIMEOUT_S}s")
    finally:
        try:
            client.disconnect()
        finally:
            client.loop_stop()

    if response_out is not None:
        response_out["status_code"] = "PUBACK" if qos else "sent (qos 0)"
        response_out["body"] = f"{topic} ({len(payload.encode('utf-8'))} bytes{', retain' if retain else ''})"
    return True


__all__ = [
    "Broker", "parse_broker", "is_mqtt_url", "render_topic", "make_client", "forward_to_mqtt",
    "qos_of", "retain_of", "TIMEOUT_S",
]
