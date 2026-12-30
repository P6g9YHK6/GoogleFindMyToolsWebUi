"""Planted secrets and personal data, then a look through everything that
leaves the app: logs, notifications, /logs, /metrics and the debug export."""

import io
import json
import logging

import httpx
import py7zr
import pytest

from tests.conftest import FAKE_CANONIC_ID
from webui import config, log_capture, notify, settings_registry
from webui.forwarders import config_store, custom, log_store, policy
from webui.url_redact import redact_urls

TOKEN = "CANARY-TOKEN-1f2e3d"
PERSONAL = ["Aunt Jo's bike", "jo@example.org", "+41 79 555 01 02", "Home sweet home", "46.519653", "6.632273",
            "356938035643809", "HomeWifi-5G"]
LOCATION = {"is_semantic": False, "latitude": 46.519653, "longitude": 6.632273, "time": 1, "accuracy": 5.0,
            "status": "CROWDSOURCED", "wifi_ssid": "HomeWifi-5G"}


@pytest.fixture
def data(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    for name in ("DEVICES_PATH", "FORWARD_LOG_PATH", "SYSTEM_LOG_PATH", "APP_SETTINGS_PATH"):
        monkeypatch.setattr(config, name, tmp_path / getattr(config, name).name)
    handler = log_capture.configure_log_capture()
    yield tmp_path
    logging.getLogger().removeHandler(handler)


def _fail_with(monkeypatch, status=None):
    def request(method, url, **_kwargs):
        req = httpx.Request(method, url)
        if status is None:
            raise httpx.ConnectError(f"can't reach {url}", request=req)
        return httpx.Response(status, request=req, text=f"no such hook {url}")
    monkeypatch.setattr(custom.httpx, "request", request)


@pytest.mark.parametrize("status", [404, 500, None])
def test_a_token_in_an_endpoint_url_stays_out_of_the_status_and_the_app_log(data, monkeypatch, status):
    sent = []

    class Apprise:
        def notify(self, title, body):
            sent.append(body)

    monkeypatch.setattr(notify._notify_executor, "submit", lambda fn, **kw: fn(**kw))
    handler = notify._AppriseLogHandler(Apprise(), logging.WARNING)
    logging.getLogger().addHandler(handler)
    try:
        _fail_with(monkeypatch, status)
        result = policy._dispatch_forward({"url": f"https://user:{TOKEN}@hook.example/{TOKEN}?k={TOKEN}"}, LOCATION)
    finally:
        logging.getLogger().removeHandler(handler)
    assert result.startswith("error")
    assert "hook.example" in result
    assert sent
    for text in (result, " ".join(sent), (data / "system.log").read_text()):
        assert TOKEN not in text


def test_urls_are_cut_down_whatever_the_scheme():
    text = f"tgram://{TOKEN}/1 or 'https://a.example:8443/{TOKEN}' or mqtt://u:{TOKEN}@b.example/t"
    assert redact_urls(text) == ("tgram://...(redacted) or 'https://a.example:8443/...(redacted)' "
                                 "or mqtt://b.example/...(redacted)")


def _export(client, **fields):
    resp = client.post("/auth/debug-export", data=fields)
    assert resp.status_code == 200, resp.text
    with py7zr.SevenZipFile(io.BytesIO(resp.content)) as archive:
        factory = py7zr.io.BytesIOFactory(10**8)
        archive.extractall(factory=factory)
        return {name: f.read().decode() for name, f in factory.products.items()}


@pytest.fixture
def full_of_canaries(client, data, monkeypatch):
    from webui.routers import debug_export

    settings_registry.save({
        "apprise_urls": f"tgram://{TOKEN}/1", "http_user": "jo@example.org", "http_password": TOKEN,
        "lost_contact_phone_number": "+41 79 555 01 02", "lost_contact_email": "jo@example.org",
        "semantic_location_map": {"Home sweet home": {"latitude": 46.519653, "longitude": 6.632273}},
        "apple_anisette_url": f"http://user:{TOKEN}@anisette.local/{TOKEN}",
    })
    config_store.set_device_config(FAKE_CANONIC_ID, {"display_name": "Aunt Jo's bike", "endpoints": []})
    log_store.append(FAKE_CANONIC_ID, "Aunt Jo's bike", "http", f"GET https://hook.example/{TOKEN}",
                     f"error: 404 for url https://hook.example/{TOKEN}", json.dumps(LOCATION),
                     f"404: 46.519653,6.632273 https://hook.example/{TOKEN}")
    log = logging.getLogger("webui.test")
    log.warning("Locate failed for Aunt Jo's bike: https://x.example/%s", TOKEN)
    log.warning("Signed in as jo@example.org near 46.519653, 6.632273 (Home sweet home)")

    details = [{"canonic_id": FAKE_CANONIC_ID, "name": "Aunt Jo's bike", "imei": "356938035643809",
                "carrier": "Swisscom", "access": ["jo@example.org"], "model": "ONE Point", "is_phone": True}]

    async def device_list():
        return {"raw_hex": "00", "text_dump": "Aunt Jo's bike jo@example.org 356938035643809", "details": details}

    async def locate_all(_devices):
        return {FAKE_CANONIC_ID: {"outcome": "ok", "locations": [LOCATION], "raw_hex": "00", "device_update_text": "x"}}

    monkeypatch.setattr(debug_export, "is_logged_in", lambda: True)
    monkeypatch.setattr(debug_export, "_fetch_device_list_debug", device_list)
    monkeypatch.setattr(debug_export, "_locate_all", locate_all)
    return client


@pytest.mark.parametrize("anonymize", ["", "true"])
def test_an_export_never_holds_a_token(full_of_canaries, anonymize):
    files = _export(full_of_canaries, include_live_query="true", include_logs="true", anonymize_locations=anonymize)
    assert "logs/system_log.txt" in files and "logs/forward_log.txt" in files
    leaking = [name for name, text in files.items() if TOKEN in text]
    assert not leaking


def test_an_anonymized_export_holds_nothing_personal(full_of_canaries):
    files = _export(full_of_canaries, include_live_query="true", include_logs="true", anonymize_locations="true")
    found = [(name, value) for name, text in files.items() for value in PERSONAL
             if value in text or json.dumps(value)[1:-1] in text]
    assert not found
    # and is still of use
    decoded, = json.loads(files["device_list/decoded.json"])
    assert decoded["model"] == "ONE Point"
    assert decoded["name"] == "device-1"
    assert "Locate failed for device-1" in files["logs/system_log.txt"]


def test_metrics_and_pages_show_no_token(full_of_canaries):
    for path in ("/metrics", "/auth", "/auth/settings/yaml"):
        text = full_of_canaries.get(path).text
        assert f"http_password: {TOKEN}" not in text
        if path == "/metrics":
            assert TOKEN not in text
