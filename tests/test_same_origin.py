"""Another website open in the same browser can't change anything here, and
can't listen in either."""

import pytest
from starlette.websockets import WebSocketDisconnect

from webui import config

SAVE = "/auth/settings/account/apple"
FORM = {"apple_anisette_url": ""}


@pytest.mark.parametrize("headers, status", [
    ({}, 200),  # curl, scripts, Home Assistant
    ({"origin": "http://testserver"}, 200),
    ({"origin": "http://testserver:4321"}, 200),  # a proxy that drops the port
    ({"origin": "https://gfmt.example.com", "x-forwarded-host": "gfmt.example.com"}, 200),
    ({"origin": "https://gfmt.example.com", "sec-fetch-site": "same-origin"}, 200),
    ({"origin": "https://evil.example"}, 403),
    ({"origin": "https://evil.example", "sec-fetch-site": "cross-site"}, 403),
    ({"origin": "https://testserver.evil.example"}, 403),
    ({"origin": "null"}, 403),
])
def test_who_may_change_something(client, headers, status):
    assert client.post(SAVE, data=FORM, headers=headers).status_code == status


def test_a_trusted_address_may(client, monkeypatch):
    monkeypatch.setattr(config, "TRUSTED_ORIGINS", "gfmt.example.com, https://other.example")
    for origin in ("https://gfmt.example.com", "https://other.example"):
        assert client.post(SAVE, data=FORM, headers={"origin": origin}).status_code == 200
    refused = client.post(SAVE, data=FORM, headers={"origin": "https://evil.example"})
    assert refused.status_code == 403
    assert "TRUSTED_ORIGINS" in refused.text


def test_reading_a_page_isnt_affected(client):
    assert client.get("/auth", headers={"origin": "https://evil.example"}).status_code == 200


@pytest.mark.parametrize("path", ["/ws/locations", "/ws/provision", "/ws/firmware", "/vnc/websockify"])
def test_websockets_refuse_other_sites(client, path):
    with pytest.raises(WebSocketDisconnect) as refused, \
            client.websocket_connect(path, headers={"origin": "https://evil.example"}):
        pass
    assert refused.value.code == 4403


def test_websockets_accept_this_site(client):
    with client.websocket_connect("/ws/locations", headers={"origin": "http://testserver"}):
        pass


def test_a_password_with_an_accent_works(client, monkeypatch):
    import base64
    monkeypatch.setattr(config, "HTTP_USER", "zoé")
    monkeypatch.setattr(config, "HTTP_PASSWORD", "clé-🔑")
    for password, status in (("clé-🔑", 200), ("cle", 401)):
        login = base64.b64encode(f"zoé:{password}".encode()).decode()
        assert client.get("/auth", headers={"authorization": f"Basic {login}"}).status_code == status
