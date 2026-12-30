"""Polls that end in a real request on a real socket: no fake httpx, no fake
broker. The MQTT part needs mosquitto and is skipped without it, unless
GFMT_REQUIRE_MOSQUITTO is set (CI)."""

import asyncio
import json
import logging
import os
import shutil
import socket
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import paho.mqtt.client as paho
import pytest

from webui import config, notify, scheduler
from webui.forwarders import config_store, custom, latest_values_store, log_store
from webui.forwarders.mqtt import forward_to_mqtt
from webui.forwarders.presets import PRESETS


class Receiver:
    """A destination: keeps every request, answers what it's told to."""

    def __init__(self):
        self.requests, self.answers, self.delay = [], [], 0.0
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def _any(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                outer.requests.append((self.command, self.path, body, dict(self.headers)))
                time.sleep(outer.delay)
                self.send_response(outer.answers.pop(0) if outer.answers else 200)
                self.end_headers()

            do_GET = do_POST = _any

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def times(self):
        return [int(parse_qs(urlsplit(path).query)["t"][0]) for _, path, _, _ in self.requests]


@pytest.fixture
def receivers():
    started = []

    def start():
        started.append(Receiver())
        return started[-1]

    yield start
    for r in started:
        r.server.shutdown()
        r.server.server_close()


@pytest.fixture
def tracker(monkeypatch, tmp_path):
    """One tracker whose readings the test sets, polled on demand."""
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    for name in ("DEVICES_PATH", "FORWARD_LOG_PATH", "SYSTEM_LOG_PATH"):
        monkeypatch.setattr(config, name, tmp_path / getattr(config, name).name)
    monkeypatch.setattr(scheduler, "is_logged_in", lambda: True)

    class Tracker:
        readings: list = []

        async def poll(self, *indexes):
            device = config_store.get_device_config("bike")
            await scheduler._poll_once("bike", device, [device["endpoints"][i] for i in indexes or (0,)])

        def endpoints(self, *endpoints):
            config_store.set_device_config("bike", {"display_name": "Bike #2", "endpoints": list(endpoints)})

        def statuses(self):
            return [e["status"] for e in reversed(log_store.recent_entries())]

    tracker = Tracker()

    async def locate(_canonic_id, _name, phone_status=False):
        return [dict(r) for r in tracker.readings]

    monkeypatch.setattr(scheduler, "locate_device", locate)
    return tracker


def fix(t, lat=46.5, **extra):
    return {"is_semantic": False, "latitude": lat, "longitude": 6.6, "accuracy": 12, "altitude": None, "time": t,
            "status": "CROWDSOURCED", "is_own_report": False, **extra}


def endpoint(receiver, path="/?t={{google_timestamp}}", **extra):
    return {"transport": "http", "method": "GET", "url": receiver.url + path, "cron": "* * * * *", **extra}


async def test_a_reading_that_failed_to_send_goes_out_on_the_next_poll(tracker, receivers):
    server = receivers()
    tracker.endpoints(endpoint(server))
    tracker.readings = [fix(100)]
    server.answers = [503]
    await tracker.poll()
    await tracker.poll()
    await tracker.poll()
    assert server.times() == [100, 100]  # failed, sent, then left alone
    assert [s.split(":")[0] for s in tracker.statuses()] == ["error", "ok", "skipped"]


async def test_a_destination_that_was_off_gets_the_reading_later(tracker):
    with socket.create_server(("127.0.0.1", 0)) as free:
        port = free.getsockname()[1]
    tracker.endpoints({"transport": "http", "method": "GET", "url": f"http://127.0.0.1:{port}/", "cron": "* * * * *"})
    tracker.readings = [fix(100)]
    for _ in range(3):
        await tracker.poll()
    state = latest_values_store.get_endpoint_state("bike", f"http://127.0.0.1:{port}/")
    assert state["last_forward_status"].startswith("error")
    assert state["consecutive_failures"] == 3


async def test_endpoints_on_other_schedules_each_get_every_reading(tracker, receivers):
    often, hourly = receivers(), receivers()
    tracker.endpoints(endpoint(often), endpoint(hourly))
    tracker.readings = [fix(100)]
    await tracker.poll(0)
    await tracker.poll(0)
    await tracker.poll(0, 1)
    await tracker.poll(0, 1)
    assert often.times() == hourly.times() == [100]


async def test_two_endpoints_with_the_same_url_dont_share_what_they_sent(tracker, receivers):
    server = receivers()
    post = {"method": "POST", "body_type": "raw"}
    tracker.endpoints(endpoint(server, **post, body="one"), endpoint(server, **post, body="two"))
    tracker.readings = [fix(100)]
    for due in ((0,), (0, 1), (0, 1)):
        await tracker.poll(*due)
    assert sorted(body for _, _, body, _ in server.requests) == [b"one", b"two"]


async def test_a_manual_locate_doesnt_use_up_the_reading(client, tracker, receivers):
    server = receivers()
    tracker.endpoints(endpoint(server))
    from webui import device_location_store
    tracker.readings = [fix(100)]
    device_location_store.set_last_location("bike", tracker.readings, 1)
    await tracker.poll()
    assert server.times() == [100]


async def test_after_an_update_the_last_reading_isnt_sent_again(tracker, receivers):
    server = receivers()
    tracker.endpoints(endpoint(server))
    from webui import device_location_store
    tracker.readings = [fix(100)]
    device_location_store.set_last_location("bike", tracker.readings, 1)
    latest_values_store.set_endpoint_state("bike", endpoint(server)["url"], {"last_forward_time": 1})
    await tracker.poll()
    tracker.readings = [fix(200)]
    await tracker.poll()
    assert server.times() == [200]


async def test_every_reading_goes_out_oldest_first(tracker, receivers):
    server = receivers()
    tracker.endpoints(endpoint(server, only_most_recent=False))
    tracker.readings = [fix(300), fix(100), fix(200)]
    await tracker.poll()
    assert server.times() == [100, 200, 300]
    state = latest_values_store.get_endpoint_state("bike", endpoint(server)["url"])
    assert state["last_sent_fix_time"] == 300


async def test_send_now_ends_on_the_newest_reading(tracker, receivers):
    server = receivers()
    tracker.endpoints(endpoint(server))
    tracker.readings = [fix(300), fix(200), fix(100)]
    result = await scheduler.forward_now("bike", 0)
    assert server.times() == [100, 200, 300]
    assert result["last_sent_fix_time"] == 300
    await tracker.poll()
    assert server.times() == [100, 200, 300]


async def test_a_hanging_destination_only_holds_up_itself(tracker, receivers, monkeypatch):
    monkeypatch.setattr(custom, "TIMEOUT_S", 1.5)
    slow, fast = receivers(), receivers()
    slow.delay = 3
    tracker.endpoints(endpoint(slow), endpoint(fast))
    tracker.readings = [fix(100)]
    poll = asyncio.create_task(tracker.poll(0, 1))
    for _ in range(100):
        if fast.requests:
            break
        await asyncio.sleep(0.01)
    assert fast.requests and not poll.done()
    await poll
    assert sorted(s.split(":")[0] for s in tracker.statuses()) == ["error", "ok"]


async def test_an_unwritable_data_folder_doesnt_stop_forwarding(tracker, receivers, monkeypatch):
    server = receivers()
    tracker.endpoints(endpoint(server))
    tracker.readings = [fix(100)]

    def full(*_args):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(scheduler.device_location_store, "set_last_location", full)
    await tracker.poll()
    assert server.times() == [100]


AWKWARD = {
    "no altitude, named place": {**fix(100), "semantic_name": 'Aunt "Jo" & Tom\'s', "status": "SEMANTIC"},
    "full": fix(100, altitude=410.5, battery_pct=80),
}


@pytest.mark.parametrize("reading", AWKWARD.values(), ids=list(AWKWARD))
@pytest.mark.parametrize("name", ['Bike #2', 'The "big" one', "Clés & co?x=1", "a/b 100%", "back\\slash", "鍵 🔑"])
@pytest.mark.parametrize("key", [k for k, p in PRESETS.items() if p["transport"] == "http" and p["url"]])
def test_every_http_preset_arrives_whole(receivers, key, name, reading):
    server = receivers()
    preset = dict(PRESETS[key])
    parts = urlsplit(preset["url"].replace("<token>", "token"))
    preset["url"] = f"{server.url}{parts.path}?{parts.query}"
    assert custom.forward_to_custom(preset, reading, name, name, "id", {"type": "Beacon"})

    (_, path, body, _), = server.requests
    query = parse_qs(urlsplit(path).query, keep_blank_values=True)
    if preset["body_type"] == "json":
        sent = json.dumps(json.loads(body), ensure_ascii=False)
        assert "46.5" in sent and "6.6" in sent
    else:
        assert query["lat"] == ["46.5"] and query["lon"] == ["6.6"]
        assert "100" in (query.get("timestamp") or query.get("time"))
    if "{{device_alias}}" in parts.path:
        from urllib.parse import unquote
        assert unquote(urlsplit(path).path.rsplit("/", 1)[1]) == name


@pytest.mark.parametrize("key", ["mqtt", "mqtt_home_assistant"])
@pytest.mark.parametrize("reading", AWKWARD.values(), ids=list(AWKWARD))
def test_mqtt_presets_stay_valid_json(key, reading):
    ctx = custom.build_context({}, reading, 'The "big" one', 'The "big" one', "id")
    payload = json.loads(custom._render(PRESETS[key]["body"], ctx, "json"))
    assert payload["latitude"] == 46.5


def test_values_built_into_an_old_endpoint_are_left_alone():
    ctx = custom.build_context({"variables": {"server": "http://x/y"}}, fix(1), "n")
    assert custom._render("a{{server}}", ctx, "url", {"server": ""}) == "ahttp://x/y"


# --- Notifications ----------------------------------------------------------

def _settle(server, quiet_s=1.0, limit_s=8.0):
    """Waits until nothing new arrived for a moment."""
    seen, since, end = -1, time.monotonic(), time.monotonic() + limit_s
    while time.monotonic() < end:
        if len(server.requests) != seen:
            seen, since = len(server.requests), time.monotonic()
        elif time.monotonic() - since > quiet_s:
            return
        time.sleep(0.05)


@pytest.fixture
def notifications():
    handlers = []

    def install(url):
        handlers.append(notify.configure_apprise_logging(env={"APPRISE_URLS": url}))

    yield install
    for handler in handlers:
        logging.getLogger().removeHandler(handler)


def test_a_warning_is_delivered(receivers, notifications):
    server = receivers()
    notifications(server.url.replace("http", "json") + "/hook")
    logging.getLogger("webui.test").warning("the bike moved")
    _settle(server)
    (_, path, body, _), = server.requests
    assert path == "/hook"
    assert json.loads(body)["message"] == "the bike moved"


def test_a_failing_notification_doesnt_cause_more_of_them(receivers, notifications):
    server = receivers()
    server.answers = [500] * 1000
    notifications(server.url.replace("http", "json"))
    logging.getLogger("webui.test").warning("the bike moved")
    _settle(server)
    assert len(server.requests) == 1


# --- MQTT, a real broker ----------------------------------------------------

@pytest.fixture
def broker(tmp_path):
    binary = shutil.which("mosquitto") or shutil.which("mosquitto", path="/usr/sbin:/usr/local/sbin")
    if binary is None:
        if os.environ.get("GFMT_REQUIRE_MOSQUITTO"):
            pytest.fail("mosquitto is missing")
        pytest.skip("needs mosquitto")
    with socket.create_server(("127.0.0.1", 0)) as free:
        port = free.getsockname()[1]
    passwords, conf, output = tmp_path / "passwords", tmp_path / "mosquitto.conf", tmp_path / "mosquitto.log"
    passwd = shutil.which("mosquitto_passwd") or "/usr/bin/mosquitto_passwd"
    subprocess.run([passwd, "-b", "-c", str(passwords), "gfmt", "p@ss:word"], check=True, capture_output=True)
    conf.write_text(f"listener {port} 127.0.0.1\nallow_anonymous false\npassword_file {passwords}\nuser root\n")

    class Broker:
        url = f"mqtt://gfmt:p%40ss%3Aword@127.0.0.1:{port}"
        process = None

        def start(self):
            with output.open("w") as f:
                self.process = subprocess.Popen([binary, "-c", str(conf)], stdout=f, stderr=subprocess.STDOUT)
            for _ in range(100):
                with socket.socket() as s:
                    if s.connect_ex(("127.0.0.1", port)) == 0:
                        return
                time.sleep(0.05)
            self.process.kill()
            raise AssertionError(f"mosquitto didn't start: {output.read_text()}")

        def stop(self):
            self.process.terminate()
            self.process.wait(10)

        def read(self, topic, wait_s=5.0, want=1):
            """What a client that connects now gets for a topic."""
            got, done = {}, threading.Event()
            client = paho.Client(callback_api_version=paho.CallbackAPIVersion.VERSION2)
            client.username_pw_set("gfmt", "p@ss:word")
            client.on_connect = lambda c, *_: c.subscribe(topic, qos=1)

            def on_message(_client, _userdata, msg):
                got[msg.topic] = msg.payload.decode()
                if len(got) >= want:
                    done.set()

            client.on_message = on_message
            client.connect("127.0.0.1", port)
            client.loop_start()
            done.wait(wait_s)
            client.disconnect()
            client.loop_stop()
            return got

    broker = Broker()
    broker.start()
    yield broker
    broker.stop()


def test_mqtt_keeps_the_position_for_who_connects_later(broker):
    cfg = {**PRESETS["mqtt"], "url": broker.url + "/gfmt/{{tracker_id}}/location"}
    out: dict = {}
    assert forward_to_mqtt(cfg, fix(100), "Bike", "Bike", "id1", None, out)
    assert out["status_code"] == "PUBACK"
    got = broker.read("gfmt/+/location")
    assert json.loads(got["gfmt/id1/location"])["latitude"] == 46.5


def test_mqtt_says_so_when_the_password_is_wrong(broker):
    cfg = {**PRESETS["mqtt"], "url": broker.url.replace("p%40ss", "wrong") + "/gfmt/x"}
    with pytest.raises(ConnectionRefusedError):
        forward_to_mqtt(cfg, fix(100))


async def test_mqtt_send_now_leaves_the_newest_position(tracker, broker):
    tracker.endpoints({**PRESETS["mqtt"], "url": broker.url + "/gfmt/bike", "cron": "* * * * *"})
    tracker.readings = [fix(300, lat=3.0), fix(100, lat=1.0)]
    await scheduler.forward_now("bike", 0)
    assert json.loads((await asyncio.to_thread(broker.read, "gfmt/bike"))["gfmt/bike"])["latitude"] == 3.0


async def test_home_assistant_sees_the_tracker_and_when_the_app_is_gone(tracker, broker):
    from webui import mqtt_bridge
    tracker.endpoints({**PRESETS["mqtt_home_assistant"], "url": broker.url + "/gfmt/{{tracker_id}}/location",
                       "cron": "* * * * *"})
    mqtt_bridge.start(asyncio.get_running_loop())
    try:
        got = {}
        for _ in range(20):
            got = await asyncio.to_thread(broker.read, "#", 1.0, 99)
            if "homeassistant/device/gfmt_bike/config" in got:
                break
        assert got["gfmt/status"] == "online"
        discovery = json.loads(got["homeassistant/device/gfmt_bike/config"])
        assert discovery["device"]["name"] == "Bike #2"
        assert discovery["components"]["tracker"]["json_attributes_topic"] == "gfmt/bike/location"

        # The broker restarts: announced again without anyone doing anything
        broker.stop()
        broker.start()
        for _ in range(20):
            got = await asyncio.to_thread(broker.read, "#", 1.0, 99)
            if got.get("gfmt/status") == "online":
                break
        assert "homeassistant/device/gfmt_bike/config" in got
    finally:
        await asyncio.to_thread(mqtt_bridge.stop)
    assert (await asyncio.to_thread(broker.read, "gfmt/status"))["gfmt/status"] == "offline"
