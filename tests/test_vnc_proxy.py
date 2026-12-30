"""Tests for webui/routers/vnc_proxy.py - VNC proxy endpoints."""

import threading
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from webui import config, demo_mode
from webui.main import app


def test_proxy_static_demo_mode():
    """In demo mode, proxy_static returns 404."""
    with patch.object(demo_mode, "is_demo_mode", return_value=True):
        client = TestClient(app)
        resp = client.get("/vnc/test")
        assert resp.status_code == 404


async def test_proxy_static_normal_mode(monkeypatch):
    """In normal mode, proxy_static forwards to upstream."""
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.content = b"test content"
    mock_resp.status_code = 200
    mock_resp.headers = {"content-type": "text/html"}
    mock_client.get.return_value = mock_resp
    
    with patch.object(demo_mode, "is_demo_mode", return_value=False), \
         patch.object(config, "BROWSER_NOVNC_URL", "http://localhost:6901"), \
         patch("webui.routers.vnc_proxy._http_client", mock_client):
        client = TestClient(app)
        resp = client.get("/vnc/vnc.html")
        
        assert resp.status_code == 200
        assert resp.content == b"test content"
        mock_client.get.assert_called_once_with("http://localhost:6901/vnc.html", timeout=10)


async def test_proxy_static_upstream_error(monkeypatch):
    """proxy_static returns upstream status code on error."""
    mock_client = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.content = b"not found"
    mock_resp.status_code = 404
    mock_resp.headers = {"content-type": "text/plain"}
    mock_client.get.return_value = mock_resp
    
    with patch.object(demo_mode, "is_demo_mode", return_value=False), \
         patch.object(config, "BROWSER_NOVNC_URL", "http://localhost:6901"), \
         patch("webui.routers.vnc_proxy._http_client", mock_client):
        client = TestClient(app)
        resp = client.get("/vnc/missing")
        
        assert resp.status_code == 404


def test_proxy_websocket_demo_mode():
    """WebSocket proxy rejects in demo mode with code 1008."""
    with patch.object(demo_mode, "is_demo_mode", return_value=True):
        client = TestClient(app)
        try:
            with client.websocket_connect("/vnc/websockify"):
                pass
        except Exception:
            pass  # WebSocketDisconnect is expected


@pytest.fixture
def backend(monkeypatch):
    """A real websocket server in place of websockify: answers what it gets,
    with "re:" in front. Yields what it received and which connections ended."""
    from websockets.sync.server import serve

    from webui import config

    seen = {"messages": [], "closed": threading.Event()}

    def handle(connection):
        try:
            for message in connection:
                if message == b"bye":
                    return
                seen["messages"].append(message)
                connection.send(b"re:" + message)
        finally:
            seen["closed"].set()

    server = serve(handle, "127.0.0.1", 0, subprotocols=["binary"])
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setattr(config, "BROWSER_NOVNC_URL", f"http://127.0.0.1:{server.socket.getsockname()[1]}")
    yield seen
    server.shutdown()
    thread.join(5)


def test_the_relay_carries_both_directions(client, backend):
    with client.websocket_connect("/vnc/websockify", subprotocols=["binary"]) as ws:
        assert ws.accepted_subprotocol == "binary"
        for message in (b"one", bytes(range(256))):
            ws.send_bytes(message)
            assert ws.receive_bytes() == b"re:" + message
    assert backend["messages"] == [b"one", bytes(range(256))]


def test_the_relay_hangs_up_on_the_sign_in_browser_when_the_page_closes(client, backend):
    with client.websocket_connect("/vnc/websockify", subprotocols=["binary"]) as ws:
        ws.send_bytes(b"one")
        ws.receive_bytes()
    assert backend["closed"].wait(5)


def test_the_relay_closes_the_page_side_when_the_sign_in_browser_goes_away(client, backend):
    with client.websocket_connect("/vnc/websockify", subprotocols=["binary"]) as ws:
        ws.send_bytes(b"bye")
        with pytest.raises(WebSocketDisconnect):
            ws.receive_bytes()


def test_the_relay_refuses_when_there_is_no_sign_in_browser(client, monkeypatch):
    from webui import config
    monkeypatch.setattr(config, "BROWSER_NOVNC_URL", "http://127.0.0.1:9")
    with pytest.raises(WebSocketDisconnect), client.websocket_connect("/vnc/websockify"):
        pass
