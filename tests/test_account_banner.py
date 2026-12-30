"""The "no account yet" banner on every page."""

import pytest

from webui import auth_state, demo_mode

PAGES = ["/", "/firmware", "/settings", "/tools", "/logs", "/auth"]
TEXT = "No Google account is set up yet"


@pytest.mark.parametrize("path", PAGES)
def test_every_page_points_to_the_config_page_until_an_account_is_set_up(client, monkeypatch, path):
    assert TEXT not in client.get(path).text
    monkeypatch.setattr(auth_state, "is_logged_in", lambda: False)
    page = client.get(path).text
    assert page.count(TEXT) == 1
    assert 'href="/auth">Set up an account' in page
    assert page.count("<h1") == 1 and "<nav>" in page


def test_not_in_the_demo(client, monkeypatch):
    monkeypatch.setattr(auth_state, "is_logged_in", lambda: False)
    monkeypatch.setattr(demo_mode, "is_demo_mode", lambda: True)
    assert TEXT not in client.get("/").text


def test_it_follows_the_account_without_a_reload(client, monkeypatch):
    from webui.routers import auth
    assert 'hx-trigger="account-changed from:body"' in client.get("/").text
    assert TEXT not in client.get("/auth/banner").text
    monkeypatch.setattr(auth, "clear_all_cached_values", lambda: None)
    assert client.post("/auth/clear").headers["HX-Trigger"] == "account-changed"
    monkeypatch.setattr(auth_state, "is_logged_in", lambda: False)
    assert TEXT in client.get("/auth/banner").text
