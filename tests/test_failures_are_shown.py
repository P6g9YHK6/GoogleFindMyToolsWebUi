"""What a page shows when Google fails or finds nothing, and that nothing already
on it gets lost."""

import json

import pytest

from tests.conftest import FAKE_CANONIC_ID, FAKE_DEVICE_NAME

DEVICE = f"/devices/{FAKE_CANONIC_ID}"
SETTINGS = f"/settings/devices/{FAKE_CANONIC_ID}"


@pytest.fixture(autouse=True)
def own_data(monkeypatch, tmp_path):
    from webui import config

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DEVICES_PATH", tmp_path / "devices.yaml")


@pytest.fixture
def list_fails(client, monkeypatch):
    from webui import deps
    from webui.forwarders import settings_service
    from webui.routers import devices

    def boom():
        raise RuntimeError("Google said no")

    for module in (deps, devices, settings_service):
        monkeypatch.setattr(module, "request_device_list", boom)


@pytest.fixture
def broadcasts(monkeypatch):
    from webui.routers import locate

    messages = []

    async def record(message):
        messages.append(message)

    monkeypatch.setattr(locate.manager, "broadcast", record)
    return messages


def _locate_answers(monkeypatch, answer):
    from webui.routers import locate

    async def fake(*args, **kwargs):
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(locate, "locate_device", fake)


@pytest.mark.parametrize("answer, says", [([], "Nothing new"), (RuntimeError("no key"), "no key")])
def test_a_locate_without_a_result_keeps_the_last_one(client, monkeypatch, broadcasts, answer, says):
    client.post(DEVICE + "/locate")
    assert len(broadcasts) == 1
    _locate_answers(monkeypatch, answer)
    page = client.post(DEVICE + "/locate").text
    assert says in page
    assert "1.00000, 2.00000" in page
    assert "hx-swap-oob" not in page
    assert len(broadcasts) == 1


def test_a_first_locate_without_a_result_says_so(client, monkeypatch, broadcasts):
    _locate_answers(monkeypatch, [])
    assert "No location received yet" in client.post(DEVICE + "/locate").text
    assert broadcasts == []


@pytest.mark.parametrize("path", ["/devices/table", "/settings"])
def test_a_failing_device_list_is_said_on_the_page(client, list_fails, path):
    page = client.get(path)
    assert page.status_code == 200
    assert "Google said no" in page.text


def test_a_failing_device_list_is_said_after_refresh_and_manage(client, list_fails):
    for path, form in (("/devices/refresh", {}), (DEVICE + "/lost-mode", {"enabled": "1"})):
        page = client.post(path, data=form)
        assert page.status_code == 200
        assert "Google said no" in page.text


def test_a_hostile_name_cannot_end_or_swallow_the_map_script(client, monkeypatch):
    from webui.routers import devices

    name = "<!--<script></script>"
    listed = devices.get_device_details(None)
    monkeypatch.setattr(devices, "get_device_details", lambda _: [{**listed[0], "name": name}])
    page = client.get("/devices/table").text
    data = page.split("window.seedMapMarkers(", 2)[-1].split(");\n", 1)[0]
    assert "<" not in data
    assert json.loads(data)[0]["name"] == name


def test_a_new_endpoint_knows_the_name_of_its_device(client):
    assert f'data-device-name="{FAKE_DEVICE_NAME}"' in client.get(SETTINGS + "/endpoints/blank").text


@pytest.fixture
def two_endpoints(client, monkeypatch):
    from webui import scheduler
    from webui.forwarders import config_store

    config_store.set_device_config(FAKE_CANONIC_ID, {"display_name": "Tag", "endpoints": [
        {"method": "GET", "url": url, "headers": {}, "body_type": "none", "body": "", "cron": "0 0 1 1 *"}
        for url in ("http://first/", "http://second/")
    ]})
    sent = []

    async def fake_forward_now(canonic_id, index):
        sent.append(index)
        return {"last_forward_status": "ok"}

    monkeypatch.setattr(scheduler, "forward_now", fake_forward_now)
    return sent


@pytest.mark.parametrize("position, url, sends", [
    (1, "http://second/", [1]),
    (0, "http://second/", [1]),  # the first was removed on the page, not on disk
    (0, "http://typed/", []),
    (7, "http://typed/", []),
])
def test_send_now_only_sends_the_endpoint_that_was_clicked(client, two_endpoints, position, url, sends):
    page = client.post(f"{SETTINGS}/endpoints/{position}/send-now", data={"saved_url": url})
    assert page.status_code == 200
    assert two_endpoints == sends
    assert ("Last forward: ok" if sends else "save the device first") in page.text
    assert "<input" not in page.text  # only the status line, the form stays as typed


def test_signed_out_a_part_of_a_page_never_brings_a_second_menu(client, monkeypatch):
    from webui import auth_state

    monkeypatch.setattr(auth_state, "is_logged_in", lambda: False)
    part = client.get("/logs/table", headers={"HX-Request": "true"}).text
    assert "Not signed in yet" in part and "<nav" not in part
