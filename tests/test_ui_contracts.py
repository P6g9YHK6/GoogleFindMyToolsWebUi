"""What the pages and the routes have to agree on: a form gives back what it
was filled with, and every address in the markup exists. scripts/ui/ covers
what the scripts do in between, in a real browser."""

import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlencode, urlsplit

import pytest
import yaml
from starlette.routing import Match

from tests.conftest import FAKE_CANONIC_ID

ROOT = Path(__file__).parent.parent
DEVICE = f"/settings/devices/{FAKE_CANONIC_ID}"
PAGES = ["/", "/settings", "/firmware", "/tools", "/logs", "/auth"]
FRAGMENTS = ["/devices/table", "/logs/table", "/auth/settings", "/auth/settings/yaml", "/tools/key-check/form",
             "/firmware/tracked", "/apple/account"]
DEMO_DEVICE = "/settings/devices/demo-the-decoy-keys"


class _Form(HTMLParser):
    """The name/value pairs a browser would post for the page's form."""

    def __init__(self, html):
        super().__init__()
        self.fields, self._select, self._textarea = [], None, None
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "input" and a.get("name") and "disabled" not in a:
            if a.get("type") in ("checkbox", "radio") and "checked" not in a:
                return
            self.fields.append((a["name"], a.get("value") or ""))
        elif tag == "select":
            self._select = [a.get("name"), None]
        elif tag == "option" and self._select and (self._select[1] is None or "selected" in a):
            self._select[1] = a.get("value") or ""
        elif tag == "textarea":
            self._textarea = [a.get("name"), ""]

    def handle_data(self, data):
        if self._textarea:
            self._textarea[1] += data

    def handle_endtag(self, tag):
        if tag == "select" and self._select:
            if self._select[0]:
                self.fields.append((self._select[0], self._select[1] or ""))
            self._select = None
        elif tag == "textarea" and self._textarea:
            self.fields.append(tuple(self._textarea))
            self._textarea = None


def _post(client, path, fields):
    resp = client.post(path, content=urlencode(fields), headers={"content-type": "application/x-www-form-urlencoded"})
    assert resp.status_code == 200
    assert "form-error" not in resp.text
    return resp


HTTP = {"transport": "http", "method": "GET", "url": "https://x.invalid/?a={{latitude}}&b=c", "cron": "*/5 * * * *"}
MQTT = {"transport": "mqtt", "url": "mqtt://u:p@x.invalid:1883/a/b", "body_type": "json", "body": "{}",
        "cron": "0 * * * *"}
ENDPOINTS = {
    "plain": HTTP,
    "post": {**HTTP, "method": "POST", "body_type": "json", "body": '{"a": "<b> & \\"c\\"", "lat": {{latitude}}}'},
    "form body": {**HTTP, "method": "PUT", "body_type": "form", "body": "a=1\nb={{longitude}}"},
    "raw body": {**HTTP, "method": "POST", "body_type": "raw", "body": "é ü 日本"},
    "headers": {**HTTP, "headers": {"Authorization": 'Bearer "x"', "X-Empty": ""}},
    "alias": {**HTTP, "alias": "Käthe's <server>"},
    "custom schedule": {**HTTP, "cron": "7 3 1 1 *"},
    "advanced locate": {**HTTP, "locate_mode": "advanced"},
    "movement": {**HTTP, "skip_if_close": True, "min_movement_m": 75.0},
    "stale": {**HTTP, "skip_if_stale": True, "min_update_gap_m": 45.0},
    "accuracy": {**HTTP, "skip_if_inaccurate": True, "max_accuracy_m": 20.0},
    "repeats allowed": {**HTTP, "skip_if_already_seen": False, "only_most_recent": False},
    "own reports": {**HTTP, "skip_if_not_own_report": True},
    "report types": {**HTTP, "filter_by_status": True},
    "mqtt": MQTT,
    "mqtt options": {**MQTT, "mqtt_qos": 0, "mqtt_retain": False, "mqtt_client_id": "me", "mqtt_insecure": True,
                     "ha_discovery": True},
}


@pytest.fixture(autouse=True)
def no_endpoints_left_behind():
    """The data dir is shared by the whole run."""
    from webui.forwarders import config_store

    before = config_store.load()
    yield
    config_store.save(before)


def _saved():
    from webui.forwarders import config_store

    return config_store.get_device_config(FAKE_CANONIC_ID)["endpoints"]


def _save_as_yaml(client, endpoints):
    _post(client, DEVICE + "/yaml", [("yaml_text", yaml.safe_dump({"display_name": "", "endpoints": endpoints}))])


@pytest.mark.parametrize("name", ENDPOINTS)
def test_saving_an_untouched_form_changes_nothing(client, name):
    _save_as_yaml(client, [ENDPOINTS[name]])
    assert _saved() == [ENDPOINTS[name]]
    _post(client, DEVICE, _Form(client.get(DEVICE).text).fields)
    assert _saved() == [ENDPOINTS[name]]


def test_all_kinds_of_endpoints_together_stay_apart(client):
    _save_as_yaml(client, list(ENDPOINTS.values()))
    _post(client, DEVICE, _Form(client.get(DEVICE).text).fields)
    assert _saved() == list(ENDPOINTS.values())


@pytest.mark.parametrize("name", ENDPOINTS)
def test_yaml_and_form_views_agree(client, name):
    _save_as_yaml(client, [ENDPOINTS[name]])
    as_yaml = _Form(_post(client, DEVICE + "/yaml/preview", _Form(client.get(DEVICE).text).fields).text)
    back = _Form(_post(client, DEVICE + "/form/preview", as_yaml.fields).text)
    _post(client, DEVICE, back.fields)
    assert _saved() == [ENDPOINTS[name]]


@pytest.mark.parametrize("existing", [0, 1, 2])
def test_a_blank_endpoint_can_be_added(client, existing):
    """The blank block as the browser posts it, once its placeholder id is
    replaced everywhere (issue #52: it was replaced in all but one place)."""
    _save_as_yaml(client, [HTTP] * existing)
    blank = client.get(DEVICE + "/endpoints/blank").text.replace("__NEW__", "new1")
    fields = _Form(blank).fields
    assert ("ep_order", "new1") in fields
    fields = [(k, "https://new.invalid/" if k == "ep-new1-url" else v) for k, v in fields]
    _post(client, DEVICE, _Form(client.get(DEVICE).text).fields + fields)
    assert [e["url"] for e in _saved()] == [HTTP["url"]] * existing + ["https://new.invalid/"]


def test_the_placeholder_id_is_only_where_the_script_replaces_it(client):
    script = (ROOT / "webui/static/endpoint_fields.js").read_text()
    replaced = set(re.findall(r'"([\w-]+)"', re.search(r"RELABELED_ATTRS = \[(.*?)\]", script)[1])) | {"data-ep-idx"}
    blank = client.get(DEVICE + "/endpoints/blank").text
    used = set(re.findall(r'([\w-]+)="[^"]*__NEW__[^"]*"', blank))
    assert "value" in used
    assert used <= replaced


def test_saving_the_untouched_config_page_changes_nothing(client):
    from webui import settings_store

    before = settings_store.load()
    _post(client, "/auth/settings", _Form(client.get("/auth/settings").text).fields)
    assert settings_store.load() == before


def test_a_semantic_place_survives_form_and_yaml(client):
    from webui import settings_store

    before = settings_store.load()
    try:
        fields = _Form(client.get("/auth/settings").text).fields
        fields += [("semantic_name", "Küche"), ("semantic_lat", "47.5"), ("semantic_lon", "8.5"),
                   ("semantic_alt", "400"), ("semantic_accuracy", "5"), ("semantic_match_mode", "partial")]
        _post(client, "/auth/settings", fields)
        place = settings_store.load()["semantic_location_map"]["Küche"]
        assert place["latitude"] == 47.5 and place["match_mode"] == "partial"
        _post(client, "/auth/settings/yaml", _Form(client.get("/auth/settings/yaml").text).fields)
        _post(client, "/auth/settings", _Form(client.get("/auth/settings").text).fields)
        assert settings_store.load()["semantic_location_map"] == {"Küche": place}
    finally:
        settings_store.save(before)


@pytest.fixture
def demo(client, monkeypatch):
    from webui import config

    monkeypatch.setattr(config, "DEMO_MODE", True)
    return client


def _has_route(app, method, path):
    scope = {"type": "http", "method": method, "path": path, "root_path": "", "headers": []}
    return any(r.matches(scope)[0] == Match.FULL for r in app.routes)


@pytest.mark.parametrize("page", [*PAGES, *FRAGMENTS, DEMO_DEVICE, DEMO_DEVICE + "/yaml",
                                  DEMO_DEVICE + "/endpoints/blank"])
def test_every_address_on_a_page_exists(demo, page):
    html = demo.get(page)
    assert html.status_code == 200
    links = [("GET" if attr != "hx-post" else "POST", url)
             for attr, url in re.findall(r'(?<![\w-])(hx-get|hx-post|href|action)="(/[^"]*)"', html.text)]
    missing = [(method, url) for method, url in set(links)
               if not url.startswith("//") and not _has_route(demo.app, method, urlsplit(url).path)]
    assert missing == []


def test_every_icon_exists():
    templates = ROOT / "webui/templates"
    known = set(re.findall(r'<symbol id="(i-[\w-]+)"', (templates / "base.html").read_text()))
    used = {}
    for file in [*templates.rglob("*.html"), *(ROOT / "webui/static").glob("*.js")]:
        text = re.sub(r"\{#.*?#\}", "", file.read_text(), flags=re.DOTALL)
        for icon in re.findall(r"#(i-[a-z][\w-]*)\"", text):
            used.setdefault(icon, file.name)
    assert len(used) > 10
    assert {icon: file for icon, file in used.items() if icon not in known} == {}


def test_every_script_is_built():
    """A script missing from package.json's build isn't in the image."""
    build = (ROOT / "package.json").read_text()
    scripts = {f.name for f in (ROOT / "webui/static").glob("*.js")}
    assert {s for s in scripts if f"webui/static/{s}" not in build} == set()
    for file in (ROOT / "webui/templates").rglob("*.html"):
        for name in re.findall(r"/static/dist/([\w-]+\.js)", file.read_text()):
            assert name in scripts, f"{file.name} loads {name}"


def test_a_password_guards_every_route(client, monkeypatch):
    from webui import config

    monkeypatch.setattr(config, "HTTP_USER", "me")
    monkeypatch.setattr(config, "HTTP_PASSWORD", "secret")
    checked, unguarded = 0, []
    for route, methods in client.app.openapi()["paths"].items():
        for method in methods:
            path = re.sub(r"\{[^}]+\}", "0", route)
            checked += 1
            if path != "/health" and client.request(method.upper(), path).status_code != 401:
                unguarded.append(f"{method} {path}")
    assert checked > 50
    assert unguarded == []


def test_filtering_the_logs_keeps_a_page_in_the_address_bar(client):
    pushed = client.get("/logs/table?q=a%26b&type=system&level=all").headers["HX-Push-Url"]
    assert pushed.startswith("/logs?")
    page = client.get(pushed)
    assert "<title>Logs" in page.text
    assert 'value="a&amp;b"' in page.text
    assert '<option value="system" selected' in page.text


def test_every_setting_is_on_the_config_page_once(client):
    from webui import settings_registry

    names = re.findall(r'<(?:input|select|textarea)[^>]* name="(\w+)"', client.get("/auth").text)
    keys = [s.key for s in settings_registry.SETTINGS if s.key != "semantic_location_map"]
    assert {key: names.count(key) for key in keys if names.count(key) != 1} == {}


def test_each_config_form_saves_only_what_it_shows(client):
    """A box missing from a form must not be saved as unticked."""
    from webui import settings_store

    before = settings_store.load()
    place = {"Home": {"latitude": 1.0, "longitude": 2.0, "altitude": 3.0, "accuracy": 0.0, "match_mode": "full"}}
    try:
        settings_store.save({"https_enabled": True, "semantic_location_map": place})
        _post(client, "/auth/settings/account/google", [("gfmt_browser_idle_timeout_s", "77")])
        _post(client, "/auth/settings/account/apple", [("apple_anisette_url", "http://anisette.invalid")])
        now = settings_store.load()
        assert (now["gfmt_browser_idle_timeout_s"], now["apple_anisette_url"]) == (77, "http://anisette.invalid")
        assert (now["https_enabled"], now["phone_status"], now["semantic_location_map"]) == (True, True, place)
        _post(client, "/auth/settings", _Form(client.get("/auth/settings").text).fields)
        assert settings_store.load() == now
        # Not a Google setting, so not for that form to change
        _post(client, "/auth/settings/account/google", [("https_enabled", ""), ("apple_anisette_url", "")])
        assert settings_store.load() == now
    finally:
        settings_store.save(before)


def test_a_wrong_account_setting_is_refused(client):
    from webui import settings_store

    before = settings_store.load()
    resp = client.post("/auth/settings/account/google", data={"gfmt_browser_idle_timeout_s": "many"})
    assert "form-error" in resp.text
    assert settings_store.load() == before
    assert client.post("/auth/settings/account/nobody").status_code == 404


def test_saving_yaml_refreshes_the_account_cards(client):
    from webui import settings_store

    before = settings_store.load()
    try:
        yaml_text = dict(_Form(client.get("/auth/settings/yaml").text).fields)["yaml_text"]
        yaml_text = re.sub(r"gfmt_browser_idle_timeout_s: \d+", "gfmt_browser_idle_timeout_s: 99", yaml_text)
        html = _post(client, "/auth/settings/yaml", [("yaml_text", yaml_text)]).text
        assert re.search(r'name="gfmt_browser_idle_timeout_s"[^>]*value="99"', html)
        for card in ("google-settings", "apple-settings"):
            assert re.search(rf'id="{card}"[^>]*hx-swap-oob="true"', html)
    finally:
        settings_store.save(before)
