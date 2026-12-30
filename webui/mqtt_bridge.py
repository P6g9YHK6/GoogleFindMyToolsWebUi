"""Home Assistant over MQTT: one long-lived connection per broker that has
at least one MQTT endpoint with "Home Assistant discovery" on.

The location itself still goes out through the endpoint like any other send
(webui/forwarders/mqtt.py). What needs a connection that stays open lives
here:
- discovery: each such tracker becomes a Home Assistant device (device
  tracker, sensors, Locate now / Play sound / Stop sound buttons), under a
  "Google Find My Tools" parent device;
- availability: gfmt/status is "online" while connected, and the broker
  flips it to "offline" (last will) if this app disappears, so Home
  Assistant shows the trackers as unavailable instead of keeping a stale
  position;
- the buttons: gfmt/<id>/<command> is subscribed and runs the same code
  as the web UI's own buttons;
- the Google account status sensor on the parent device.

Topics and unique ids use the tracker's id, never its name, so a rename
updates the Home Assistant device instead of creating a second one. paho
runs its callbacks on its own thread; anything async goes back to the app's
event loop through run_coroutine_threadsafe."""

import asyncio
import json
import logging
import re
import secrets
import threading
from dataclasses import dataclass

from Auth.token_cache import get_cached_value
from webui import auth_state, config, scheduler
from webui.deps import set_sound
from webui.forwarders import config_store
from webui.forwarders.custom import build_context
from webui.forwarders.mqtt import Broker, make_client, parse_broker, render_topic

logger = logging.getLogger("webui.mqtt_bridge")

BASE = "gfmt"
STATUS_TOPIC = f"{BASE}/status"
ACCOUNT_TOPIC = f"{BASE}/account"
DISCOVERY_PREFIX = "homeassistant"
PARENT_ID = BASE
COMMANDS = ("locate_now", "play_sound", "stop_sound")
ACCOUNT_REFRESH_S = 300
CLOSE_TIMEOUT_S = 3
_ORIGIN = {"name": "Google Find My Tools", "url": "https://github.com/P6g9YHK6/GoogleFindMyToolsWebUi"}


@dataclass(frozen=True)
class Tracker:
    canonic_id: str
    endpoint_index: int
    node_id: str
    name: str
    state_topic: str
    is_phone: bool
    manufacturer: str
    model: str


def node_id_for(canonic_id: str) -> str:
    """The id as a single topic level / unique_id: no / + # or spaces."""
    return re.sub(r"[^A-Za-z0-9_-]", "_", canonic_id)


def discovery_topic(node_id: str) -> str:
    return f"{DISCOVERY_PREFIX}/device/{node_id}/config"


def _sensor(node: str, key: str, name: str, state_topic: str, template: str, **extra) -> dict:
    return {
        "platform": "sensor", "unique_id": f"{node}_{key}", "name": name,
        "state_topic": state_topic, "value_template": template, **extra,
    }


def tracker_discovery(tracker: Tracker) -> dict:
    """Device-based discovery (Home Assistant 2024.11+): one retained message
    for the whole device. The sensors read the fields the Home Assistant
    preset's payload sends (presets.py's "mqtt_home_assistant")."""
    node = f"{BASE}_{tracker.node_id}"
    topic = tracker.state_topic
    components = {
        # No state_topic: Home Assistant then works out home/away/zone from
        # the latitude/longitude/gps_accuracy attributes itself. With one it
        # takes the payload as the state and never leaves "unknown".
        "tracker": {
            "platform": "device_tracker", "unique_id": f"{node}_tracker", "name": None,
            "json_attributes_topic": topic, "source_type": "gps",
        },
        "last_seen": _sensor(
            node, "last_seen", "Last seen", topic,
            "{{ (value_json.fix_time | int) | timestamp_custom('%Y-%m-%dT%H:%M:%S+00:00', false) }}",
            device_class="timestamp",
        ),
        "location_status": _sensor(node, "location_status", "Location status", topic, "{{ value_json.freshness }}"),
        "accuracy": _sensor(
            node, "accuracy", "Accuracy", topic, "{{ value_json.gps_accuracy }}",
            unit_of_measurement="m", device_class="distance", entity_category="diagnostic",
        ),
        "report_kind": _sensor(
            node, "report_kind", "Report kind", topic, "{{ value_json.status }}", entity_category="diagnostic",
        ),
        "own_report": _sensor(
            node, "own_report", "Own report", topic, "{{ value_json.own_report }}", entity_category="diagnostic",
        ),
    }
    if tracker.is_phone:
        # "None" (blank battery) is MQTT's own "unknown" payload.
        components["battery"] = _sensor(
            node, "battery", "Battery", topic, "{{ value_json.battery_level | int(none) }}",
            unit_of_measurement="%", device_class="battery", entity_category="diagnostic",
        )
    for command, name, icon in (
        ("locate_now", "Locate now", "mdi:crosshairs-gps"),
        ("play_sound", "Play sound", "mdi:volume-high"),
        ("stop_sound", "Stop sound", "mdi:volume-off"),
    ):
        components[command] = {
            "platform": "button", "unique_id": f"{node}_{command}", "name": name, "icon": icon,
            "command_topic": f"{BASE}/{tracker.node_id}/{command}", "payload_press": "PRESS",
        }
    device = {"identifiers": [node], "name": tracker.name, "via_device": PARENT_ID}
    if tracker.manufacturer:
        device["manufacturer"] = tracker.manufacturer
    if tracker.model:
        device["model"] = tracker.model
    return {
        "device": device, "origin": {**_ORIGIN, "sw": config.GFMT_BUILD_SHA},
        "availability_topic": STATUS_TOPIC, "components": components,
    }


def parent_discovery() -> dict:
    return {
        "device": {
            "identifiers": [PARENT_ID], "name": "Google Find My Tools", "manufacturer": "GoogleFindMyTools",
            "sw_version": config.GFMT_BUILD_SHA,
        },
        "origin": {**_ORIGIN, "sw": config.GFMT_BUILD_SHA},
        "components": {
            # Not tied to availability itself: it's what shows "offline".
            "status": {
                "platform": "binary_sensor", "unique_id": f"{PARENT_ID}_status", "name": "Status",
                "state_topic": STATUS_TOPIC, "payload_on": "online", "payload_off": "offline",
                "device_class": "connectivity", "entity_category": "diagnostic",
            },
            "account": {
                "platform": "sensor", "unique_id": f"{PARENT_ID}_account", "name": "Google account",
                "state_topic": ACCOUNT_TOPIC, "value_template": "{{ value_json.state }}",
                "json_attributes_topic": ACCOUNT_TOPIC, "availability_topic": STATUS_TOPIC,
                "icon": "mdi:google",
            },
        },
    }


def account_status() -> dict:
    signed_in = auth_state.is_logged_in()
    store_ok = auth_state.auth_store_ok()
    shared_key_ready = get_cached_value("shared_key") is not None
    needs_sign_in = not signed_in or not store_ok
    needs_e2ee = signed_in and not shared_key_ready
    state = "needs_sign_in" if needs_sign_in else "needs_e2ee_confirmation" if needs_e2ee else "ok"
    return {
        "state": state, "signed_in": signed_in, "auth_store_ok": store_ok, "shared_key_ready": shared_key_ready,
        "needs_sign_in": needs_sign_in, "needs_e2ee_confirmation": needs_e2ee,
    }


async def _run_command(tracker: Tracker, command: str) -> None:
    logger.info("Home Assistant: %s for %s", command.replace("_", " "), tracker.name)
    try:
        if command == "locate_now":
            # Locates and publishes through this same endpoint, like Send now.
            if await scheduler.forward_now(tracker.canonic_id, tracker.endpoint_index) is None:
                logger.warning("Home Assistant: %s no longer has that endpoint", tracker.name)
        else:
            await set_sound(tracker.canonic_id, command == "play_sound", tracker.name)
    except Exception:
        logger.exception("Home Assistant: %s failed for %s", command.replace("_", " "), tracker.name)


class _Connection:
    def __init__(self, broker: Broker, insecure: bool, loop: asyncio.AbstractEventLoop):
        self.broker = broker
        self.loop = loop
        self.lock = threading.Lock()
        self.trackers: dict[str, Tracker] = {}
        self.published: set[str] = set()
        self.connected = False
        self.last_account: dict | None = None
        self.client = make_client(broker, f"gfmt-bridge-{secrets.token_hex(4)}", insecure)
        self.client.will_set(STATUS_TOPIC, "offline", qos=1, retain=True)
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message
        self.client.reconnect_delay_set(1, 120)
        # Async: retries in the background until the broker is reachable.
        self.client.connect_async(broker.host, broker.port, keepalive=60)
        self.client.loop_start()

    def _publish(self, topic: str, payload, retain: bool = True):
        if not isinstance(payload, str):
            payload = json.dumps(payload)
        return self.client.publish(topic, payload, qos=1, retain=retain)

    def _on_connect(self, _client, _userdata, _flags, reason_code, _properties):
        if reason_code.is_failure:
            logger.warning("Home Assistant MQTT: %s:%s refused the connection: %s",
                           self.broker.host, self.broker.port, reason_code)
            return
        logger.info("Home Assistant MQTT: connected to %s:%s", self.broker.host, self.broker.port)
        with self.lock:
            self.connected = True
            self._publish(STATUS_TOPIC, "online")
            self._publish(discovery_topic(PARENT_ID), parent_discovery())
            for command in COMMANDS:
                self.client.subscribe(f"{BASE}/+/{command}", qos=1)
            self._publish_trackers()
            self.last_account = None
        self.publish_account()

    def _on_disconnect(self, _client, _userdata, _flags, reason_code, _properties):
        with self.lock:
            self.connected = False
        if reason_code.is_failure:
            logger.warning("Home Assistant MQTT: lost %s:%s (%s), reconnecting",
                           self.broker.host, self.broker.port, reason_code)

    def _on_message(self, _client, _userdata, msg):
        parts = msg.topic.split("/")
        if len(parts) != 3 or parts[0] != BASE or parts[2] not in COMMANDS:
            return
        if msg.retain:
            # A retained command would fire again on every reconnect.
            logger.warning("Home Assistant MQTT: ignoring retained command on %s", msg.topic)
            return
        with self.lock:
            tracker = self.trackers.get(parts[1])
        if tracker is None:
            logger.warning("Home Assistant MQTT: command for unknown tracker %s", parts[1])
            return
        asyncio.run_coroutine_threadsafe(_run_command(tracker, parts[2]), self.loop)

    def _publish_trackers(self):
        """Caller holds self.lock. Removes what's gone, (re)announces the rest."""
        for node_id in self.published - set(self.trackers):
            self._publish(discovery_topic(f"{BASE}_{node_id}"), "")
        for tracker in self.trackers.values():
            self._publish(discovery_topic(f"{BASE}_{tracker.node_id}"), tracker_discovery(tracker))
        self.published = set(self.trackers)

    def set_trackers(self, trackers: dict[str, Tracker]):
        with self.lock:
            self.trackers = trackers
            if self.connected:
                self._publish_trackers()

    def publish_account(self):
        status = account_status()
        with self.lock:
            if not self.connected or status == self.last_account:
                return
            self.last_account = status
            self._publish(ACCOUNT_TOPIC, status)

    def close(self, remove_devices: bool, say_offline: bool = True):
        """remove_devices: no tracker here wants Home Assistant anymore, so
        take their devices out of it too (not on a plain shutdown).
        say_offline: off when another login on the same broker stays, the
        status topic is shared between them."""
        try:
            with self.lock:
                infos = []
                if self.connected:
                    if remove_devices:
                        self.trackers = {}
                        self._publish_trackers()
                    if say_offline:
                        infos.append(self._publish(STATUS_TOPIC, "offline"))
            for info in infos:
                info.wait_for_publish(CLOSE_TIMEOUT_S)
        except Exception as e:
            logger.debug("Home Assistant MQTT: close: %s", e)
        finally:
            self.client.disconnect()
            self.client.loop_stop()


_loop: asyncio.AbstractEventLoop | None = None
_connections: dict[tuple, _Connection] = {}
_account_task: asyncio.Task | None = None


def _wanted() -> dict[tuple, tuple[Broker, bool, dict[str, Tracker]]]:
    wanted: dict[tuple, tuple[Broker, bool, dict[str, Tracker]]] = {}
    for canonic_id, device_cfg in config_store.all_devices().items():
        meta = device_cfg.get("device_meta") or {}
        name = device_cfg.get("display_name") or device_cfg.get("google_name") or canonic_id
        for index, endpoint in enumerate(device_cfg.get("endpoints") or []):
            if endpoint.get("transport") != "mqtt" or not endpoint.get("ha_discovery"):
                continue
            try:
                broker = parse_broker(endpoint.get("url") or "")
                ctx = build_context(endpoint, {}, device_cfg.get("google_name") or name, name, canonic_id, meta)
                state_topic = render_topic(broker.topic_template, ctx)
            except ValueError as e:
                logger.warning("Home Assistant MQTT: skipping %s: %s", name, e)
                continue
            insecure = bool(endpoint.get("mqtt_insecure"))
            key = (broker.scheme, broker.host, broker.port, broker.username, broker.password, insecure)
            tracker = Tracker(
                canonic_id=canonic_id, endpoint_index=index, node_id=node_id_for(canonic_id), name=name,
                state_topic=state_topic,
                is_phone=meta.get("type") == "Phone" or canonic_id.startswith("android-"),
                manufacturer=meta.get("manufacturer") or "", model=meta.get("model") or "",
            )
            wanted.setdefault(key, (broker, insecure, {}))[2][tracker.node_id] = tracker
    return wanted


def sync():
    """Brings connections and discovery in line with the saved endpoints.
    Called at startup and after every device save; a no-op until start()."""
    if _loop is None:
        return
    wanted = _wanted()
    for key in [k for k in _connections if k not in wanted]:
        # Off the event loop: it waits a moment for the removals to go out.
        still_there = any(other[1:3] == key[1:3] for other in wanted)
        threading.Thread(target=_connections.pop(key).close, args=(True, not still_there), daemon=True).start()
    for key, (broker, insecure, trackers) in wanted.items():
        if key not in _connections:
            _connections[key] = _Connection(broker, insecure, _loop)
        _connections[key].set_trackers(trackers)


async def _account_loop():
    while True:
        await asyncio.sleep(ACCOUNT_REFRESH_S)
        for connection in list(_connections.values()):
            connection.publish_account()


def start(loop: asyncio.AbstractEventLoop):
    global _loop, _account_task
    _loop = loop
    sync()
    _account_task = loop.create_task(_account_loop())


def stop():
    global _loop, _account_task
    if _account_task is not None:
        _account_task.cancel()
        _account_task = None
    for connection in _connections.values():
        connection.close(remove_devices=False)
    _connections.clear()
    _loop = None
