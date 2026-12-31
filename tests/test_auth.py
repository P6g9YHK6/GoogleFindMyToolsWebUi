def test_auth_page(client):
    resp = client.get("/auth")
    assert resp.status_code == 200


def test_auth_status_fragment_logged_in(client):
    # is_logged_in() is stubbed True by default (see conftest.stub_backend), but no real
    # credentials exist in the test secrets dir, so the diagnostics breakdown is all "missing".
    resp = client.get("/auth/status")
    assert resp.status_code == 200
    assert "Signed in" in resp.text
    assert "not yet confirmed" in resp.text  # shared_key never cached either
    assert resp.text.count("<em>missing</em>") == 5


def test_auth_status_fragment_not_logged_in(client, monkeypatch):
    from webui.routers import auth

    monkeypatch.setattr(auth, "is_logged_in", lambda: False)
    resp = client.get("/auth/status")
    assert resp.status_code == 200
    assert "Not signed in" in resp.text


def test_auth_clear(client):
    resp = client.post("/auth/clear")
    assert resp.status_code == 200


def test_auth_clear_refused_while_signing_in(client, monkeypatch):
    import webui.browser_provisioning as browser_provisioning

    monkeypatch.setattr(browser_provisioning, "is_active", lambda: True)
    resp = client.post("/auth/clear")
    assert resp.status_code == 200
    assert "sign-in is currently in progress" in resp.text


def test_auth_login_start(client, monkeypatch):
    import webui.browser_provisioning as browser_provisioning

    async def fake_start():
        return {"started": True, "state": browser_provisioning.get_state()}

    monkeypatch.setattr(browser_provisioning, "start", fake_start)
    resp = client.post("/auth/login/start")
    assert resp.status_code == 200
    assert resp.json()["started"] is True


def test_auth_login_poll(client):
    resp = client.get("/auth/login/poll")
    assert resp.status_code == 200
    assert resp.json()["phase"] == "idle"


def test_auth_queue_status_reflects_live_waiting_count(client, monkeypatch):
    from webui.routers import auth

    monkeypatch.setattr(auth.query_gate, "waiting", 0)
    resp = client.get("/auth/queue")
    assert resp.status_code == 200
    assert "0 requests waiting" in resp.text

    monkeypatch.setattr(auth.query_gate, "waiting", 1)
    resp = client.get("/auth/queue")
    assert "1 request waiting" in resp.text


def test_app_settings_round_trip(client, tmp_path, monkeypatch):
    monkeypatch.delenv("QUERY_THROTTLE_MAX", raising=False)
    monkeypatch.delenv("QUERY_MIN_SPREAD_S", raising=False)
    import logging

    from webui import config, notify, settings_store

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "APP_SETTINGS_PATH", tmp_path / "config.yaml")

    # Saving settings reconfigures Apprise for real (see routers/auth.py) -
    # stub it out so this test never actually touches the network.
    class FakeApprise:
        def add(self, url):
            return True

    monkeypatch.setattr(notify.apprise, "Apprise", FakeApprise)

    try:
        resp = client.post("/auth/settings/account/google", data={
            "query_throttle_max": "5",
            "query_throttle_window_s": "30",
            "query_min_spread_s": "0.5",
        })
        assert resp.status_code == 200
        assert "Saved." in resp.text
        assert 'value="5"' in resp.text

        resp = client.post("/auth/settings", data={
            "apprise_urls": "json://example.com/hook",
            "apprise_notify_level": "ERROR",
            "general_outage_hours": "24",
        })
        assert resp.status_code == 200
        assert "Saved." in resp.text

        saved = settings_store.load()
        assert saved["query_throttle_max"] == 5
        assert saved["query_throttle_window_s"] == 30.0
        assert saved["query_min_spread_s"] == 0.5
        assert saved["apprise_urls"] == "json://example.com/hook"
        assert saved["apprise_notify_level"] == "ERROR"
        assert saved["general_outage_hours"] == 24.0

        # A fresh GET of the Config page reflects the saved settings too.
        page = client.get("/auth")
        assert 'value="json://example.com/hook"' not in page.text  # it's a textarea, not an input
        assert "json://example.com/hook" in page.text
    finally:
        # configure_apprise_logging() really did install a handler on the
        # webui logger (with our FakeApprise inside it) - don't leave it
        # attached for every other test in the session to trip over.
        for handler in list(logging.getLogger("webui").handlers):
            if isinstance(handler, notify._AppriseLogHandler):
                logging.getLogger("webui").removeHandler(handler)


def test_app_settings_semantic_location_map_round_trips(client, tmp_path, monkeypatch):
    """The semantic-name/lat/lon rows (see routers/auth.py's
    _parse_semantic_map_form) are a dynamic table, posted as parallel
    semantic_name[]/semantic_lat[]/semantic_lon[] lists rather than named
    Form(...) params - a blank name (an untouched "+ Add row" row left
    empty) is dropped rather than saved as a bogus entry."""
    from webui import config, settings_store

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "APP_SETTINGS_PATH", tmp_path / "config.yaml")
    _stub_apprise(monkeypatch)

    try:
        resp = client.post("/auth/settings", data={
            "apprise_urls": "", "apprise_notify_level": "WARNING",
            "semantic_name": ["Nest Mini - Living Room", ""],
            "semantic_lat": ["45.0", ""],
            "semantic_lon": ["9.0", ""],
            "semantic_alt": ["120.0", ""],
            "semantic_match_mode": ["partial", "full"],
        })
        assert resp.status_code == 200
        assert "Nest Mini - Living Room" in resp.text

        saved = settings_store.load()
        assert saved["semantic_location_map"] == {
            "Nest Mini - Living Room": {
                "latitude": 45.0, "longitude": 9.0, "altitude": 120.0, "accuracy": 0.0, "match_mode": "partial",
            },
        }

        # A fresh GET of the Config page reflects the saved mapping too.
        page = client.get("/auth")
        assert "Nest Mini - Living Room" in page.text
    finally:
        _remove_apprise_handlers()


def test_app_settings_semantic_location_map_defaults_match_mode_to_full(client, tmp_path, monkeypatch):
    """A row posted with no semantic_match_mode value (or an unrecognized
    one) falls back to "full" rather than dropping the row - see
    routers/auth.py's _parse_semantic_map_form."""
    from webui import config, settings_store

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "APP_SETTINGS_PATH", tmp_path / "config.yaml")
    _stub_apprise(monkeypatch)

    try:
        resp = client.post("/auth/settings", data={
            "apprise_urls": "", "apprise_notify_level": "WARNING",
            "semantic_name": ["Home"],
            "semantic_lat": ["1.0"],
            "semantic_lon": ["2.0"],
            "semantic_alt": ["5.0"],
            # No semantic_match_mode posted at all for this row.
        })
        assert resp.status_code == 200
        assert settings_store.load()["semantic_location_map"] == {
            "Home": {"latitude": 1.0, "longitude": 2.0, "altitude": 5.0, "accuracy": 0.0, "match_mode": "full"},
        }
    finally:
        _remove_apprise_handlers()


def test_app_settings_semantic_location_map_saves_accuracy_and_falls_back_to_0(client, tmp_path, monkeypatch):
    """Accuracy is optional: blank or invalid keeps the row, at 0."""
    from webui import config, settings_store

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "APP_SETTINGS_PATH", tmp_path / "config.yaml")
    _stub_apprise(monkeypatch)

    try:
        resp = client.post("/auth/settings", data={
            "apprise_urls": "", "apprise_notify_level": "WARNING",
            "semantic_name": ["Set", "Blank", "Negative"],
            "semantic_lat": ["1.0", "1.0", "1.0"],
            "semantic_lon": ["2.0", "2.0", "2.0"],
            "semantic_alt": ["5.0", "5.0", "5.0"],
            "semantic_accuracy": ["25.5", "", "-1"],
        })
        assert resp.status_code == 200
        saved = settings_store.load()["semantic_location_map"]
        assert {name: entry["accuracy"] for name, entry in saved.items()} == {"Set": 25.5, "Blank": 0.0, "Negative": 0.0}
        assert 'name="semantic_accuracy" value="25.5"' in client.get("/auth").text
    finally:
        _remove_apprise_handlers()


def test_to_semantic_map_keeps_accuracy_and_rejects_a_bad_one():
    """The YAML path: unlike the form, a bad value here is an error to show."""
    import pytest

    from webui.routers.auth import _to_semantic_map

    base ={"latitude": 1.0, "longitude": 2.0, "altitude": 5.0}
    assert _to_semantic_map({"Home": {**base, "accuracy": 25}})["Home"]["accuracy"] == 25.0
    assert _to_semantic_map({"Home": base})["Home"]["accuracy"] == 0.0
    for bad in (-1, "not-a-number", float("nan"), float("inf")):
        with pytest.raises(ValueError):
            _to_semantic_map({"Home": {**base, "accuracy": bad}})


def test_app_settings_semantic_location_map_requires_altitude(client, tmp_path, monkeypatch):
    """A row posted with no semantic_alt value (or a non-numeric one) is
    dropped entirely, same as a missing/non-numeric latitude or longitude -
    altitude is required, not optional."""
    from webui import config, settings_store

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "APP_SETTINGS_PATH", tmp_path / "config.yaml")
    _stub_apprise(monkeypatch)

    try:
        resp = client.post("/auth/settings", data={
            "apprise_urls": "", "apprise_notify_level": "WARNING",
            "semantic_name": ["Home", "Office"],
            "semantic_lat": ["1.0", "3.0"],
            "semantic_lon": ["2.0", "4.0"],
            "semantic_alt": ["", "not-a-number"],
        })
        assert resp.status_code == 200
        assert settings_store.load()["semantic_location_map"] == {}
    finally:
        _remove_apprise_handlers()


def test_app_settings_semantic_location_map_drops_a_row_with_non_numeric_coordinates(client, tmp_path, monkeypatch):
    from webui import config, settings_store

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "APP_SETTINGS_PATH", tmp_path / "config.yaml")
    _stub_apprise(monkeypatch)

    try:
        resp = client.post("/auth/settings", data={
            "apprise_urls": "", "apprise_notify_level": "WARNING",
            "semantic_name": ["Bad Row"], "semantic_lat": ["not-a-number"], "semantic_lon": ["9.0"],
        })
        assert resp.status_code == 200
        assert settings_store.load()["semantic_location_map"] == {}
    finally:
        _remove_apprise_handlers()


def _stub_apprise(monkeypatch):
    from webui import notify

    class FakeApprise:
        def add(self, url):
            return True

    monkeypatch.setattr(notify.apprise, "Apprise", FakeApprise)


def _remove_apprise_handlers():
    import logging

    from webui import notify

    for handler in list(logging.getLogger("webui").handlers):
        if isinstance(handler, notify._AppriseLogHandler):
            logging.getLogger("webui").removeHandler(handler)


def test_app_settings_yaml_view_shows_current_settings(client, tmp_path, monkeypatch):
    from webui import config

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "APP_SETTINGS_PATH", tmp_path / "config.yaml")

    resp = client.get("/auth/settings/yaml")
    assert resp.status_code == 200
    assert "query_throttle_max:" in resp.text
    assert 'data-settings-view="yaml"' in resp.text


def test_app_settings_form_route_switches_back_from_yaml_view(client):
    resp = client.get("/auth/settings")
    assert resp.status_code == 200
    assert 'data-settings-view="form"' in resp.text
    assert 'name="general_outage_hours"' in resp.text


def test_save_app_settings_yaml_persists_and_switches_back_to_form(client, tmp_path, monkeypatch):
    monkeypatch.delenv("QUERY_THROTTLE_MAX", raising=False)
    monkeypatch.delenv("QUERY_MIN_SPREAD_S", raising=False)
    from webui import config, settings_store

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "APP_SETTINGS_PATH", tmp_path / "config.yaml")
    _stub_apprise(monkeypatch)

    try:
        yaml_text = (
            "query_throttle_max: 9\n"
            "query_throttle_window_s: 45.0\n"
            "query_min_spread_s: 2.0\n"
            "apprise_urls: json://yaml.example/hook\n"
            "apprise_notify_level: CRITICAL\n"
            "semantic_location_map: {}\n"
        )
        resp = client.post("/auth/settings/yaml", data={"yaml_text": yaml_text})
        assert resp.status_code == 200
        assert 'value="9"' in resp.text  # switched back to the form view
        assert 'data-settings-view="form"' in resp.text

        saved = settings_store.load()
        assert saved["query_throttle_max"] == 9
        assert saved["apprise_urls"] == "json://yaml.example/hook"
        assert saved["apprise_notify_level"] == "CRITICAL"
        # Left out of the YAML above - kept at its default, not a "missing key" error.
        assert saved["general_outage_hours"] == 0
    finally:
        _remove_apprise_handlers()


def test_save_app_settings_yaml_persists_a_semantic_location_map(client, tmp_path, monkeypatch):
    from webui import config, settings_store

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "APP_SETTINGS_PATH", tmp_path / "config.yaml")
    _stub_apprise(monkeypatch)

    try:
        yaml_text = (
            "query_throttle_max: 9\n"
            "query_throttle_window_s: 45.0\n"
            "query_min_spread_s: 2.0\n"
            "apprise_urls: \"\"\n"
            "apprise_notify_level: WARNING\n"
            "semantic_location_map:\n"
            "  Nest Mini - Living Room:\n"
            "    latitude: 45.0\n"
            "    longitude: 9.0\n"
            "    altitude: 120.0\n"
        )
        resp = client.post("/auth/settings/yaml", data={"yaml_text": yaml_text})
        assert resp.status_code == 200

        saved = settings_store.load()
        # No match_mode in the posted YAML - defaults to "full".
        assert saved["semantic_location_map"] == {
            "Nest Mini - Living Room": {"latitude": 45.0, "longitude": 9.0, "altitude": 120.0, "accuracy": 0.0, "match_mode": "full"},
        }
    finally:
        _remove_apprise_handlers()


def test_save_app_settings_yaml_persists_a_partial_match_semantic_location_map(client, tmp_path, monkeypatch):
    from webui import config, settings_store

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "APP_SETTINGS_PATH", tmp_path / "config.yaml")
    _stub_apprise(monkeypatch)

    try:
        yaml_text = (
            "query_throttle_max: 9\n"
            "query_throttle_window_s: 45.0\n"
            "query_min_spread_s: 2.0\n"
            "apprise_urls: \"\"\n"
            "apprise_notify_level: WARNING\n"
            "semantic_location_map:\n"
            "  Living Room:\n"
            "    latitude: 45.0\n"
            "    longitude: 9.0\n"
            "    altitude: 120.0\n"
            "    match_mode: partial\n"
        )
        resp = client.post("/auth/settings/yaml", data={"yaml_text": yaml_text})
        assert resp.status_code == 200

        saved = settings_store.load()
        assert saved["semantic_location_map"] == {
            "Living Room": {"latitude": 45.0, "longitude": 9.0, "altitude": 120.0, "accuracy": 0.0, "match_mode": "partial"},
        }
    finally:
        _remove_apprise_handlers()


def test_save_app_settings_yaml_persists_a_semantic_location_map_altitude(client, tmp_path, monkeypatch):
    from webui import config, settings_store

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "APP_SETTINGS_PATH", tmp_path / "config.yaml")
    _stub_apprise(monkeypatch)

    try:
        yaml_text = (
            "query_throttle_max: 9\n"
            "query_throttle_window_s: 45.0\n"
            "query_min_spread_s: 2.0\n"
            "apprise_urls: \"\"\n"
            "apprise_notify_level: WARNING\n"
            "semantic_location_map:\n"
            "  Nest Mini - Living Room:\n"
            "    latitude: 45.0\n"
            "    longitude: 9.0\n"
            "    altitude: 120.0\n"
        )
        resp = client.post("/auth/settings/yaml", data={"yaml_text": yaml_text})
        assert resp.status_code == 200

        saved = settings_store.load()
        assert saved["semantic_location_map"] == {
            "Nest Mini - Living Room": {
                "latitude": 45.0, "longitude": 9.0, "altitude": 120.0, "accuracy": 0.0, "match_mode": "full",
            },
        }
    finally:
        _remove_apprise_handlers()


def test_save_app_settings_yaml_rejects_an_invalid_match_mode(client, tmp_path, monkeypatch):
    from webui import config, settings_store

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "APP_SETTINGS_PATH", tmp_path / "config.yaml")

    before = settings_store.load()
    yaml_text = (
        "query_throttle_max: 9\n"
        "query_throttle_window_s: 45.0\n"
        "query_min_spread_s: 2.0\n"
        "apprise_urls: \"\"\n"
        "apprise_notify_level: WARNING\n"
        "semantic_location_map:\n"
        "  Nest Mini - Living Room:\n"
        "    latitude: 45.0\n"
        "    longitude: 9.0\n"
        "    match_mode: sometimes\n"
    )
    resp = client.post("/auth/settings/yaml", data={"yaml_text": yaml_text})
    assert resp.status_code == 200
    assert "Invalid YAML" in resp.text
    assert settings_store.load() == before


def test_save_app_settings_yaml_rejects_a_malformed_semantic_location_map(client, tmp_path, monkeypatch):
    from webui import config, settings_store

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "APP_SETTINGS_PATH", tmp_path / "config.yaml")

    before = settings_store.load()
    yaml_text = (
        "query_throttle_max: 9\n"
        "query_throttle_window_s: 45.0\n"
        "query_min_spread_s: 2.0\n"
        "apprise_urls: \"\"\n"
        "apprise_notify_level: WARNING\n"
        "semantic_location_map:\n"
        "  Nest Mini - Living Room: not-a-mapping\n"
    )
    resp = client.post("/auth/settings/yaml", data={"yaml_text": yaml_text})
    assert resp.status_code == 200
    assert "Invalid YAML" in resp.text
    assert settings_store.load() == before


def test_save_app_settings_yaml_rejects_invalid_yaml_without_persisting(client, tmp_path, monkeypatch):
    from webui import config, settings_store

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "APP_SETTINGS_PATH", tmp_path / "config.yaml")

    before = settings_store.load()
    resp = client.post("/auth/settings/yaml", data={"yaml_text": "not: valid: yaml: ["})
    assert resp.status_code == 200
    assert "Invalid YAML" in resp.text
    assert 'data-settings-view="yaml"' in resp.text  # still in the YAML view

    assert settings_store.load() == before


def test_save_app_settings_yaml_rejects_an_unknown_key(client, tmp_path, monkeypatch):
    from webui import config, settings_store

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "APP_SETTINGS_PATH", tmp_path / "config.yaml")

    before = settings_store.load()
    resp = client.post("/auth/settings/yaml", data={"yaml_text": "no_such_setting: 5\n"})
    assert resp.status_code == 200
    assert "Invalid YAML" in resp.text and "no_such_setting" in resp.text
    assert settings_store.load() == before


def _settings_file(monkeypatch, tmp_path):
    from webui import config
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "APP_SETTINGS_PATH", tmp_path / "config.yaml")


def test_env_set_setting_is_locked_on_the_config_page(client, tmp_path, monkeypatch):
    _settings_file(monkeypatch, tmp_path)
    monkeypatch.setenv("LOCATE_TIMEOUT_S", "77")
    page = client.get("/auth/settings").text
    assert 'name="locate_timeout_s"' in page
    field = page[page.index('name="locate_timeout_s"'):][:200]
    assert 'value="77"' in field and "disabled" in field
    assert ">LOCATE_TIMEOUT_S<" in page


def test_saving_a_restart_setting_says_so(client, tmp_path, monkeypatch):
    _settings_file(monkeypatch, tmp_path)
    _stub_apprise(monkeypatch)
    try:
        resp = client.post("/auth/settings", data={"locate_timeout_s": "90", "phone_status": "1"})
        assert "Restart the container to apply: Locate timeout (s)" in resp.text
        resp = client.post("/auth/settings", data={"locate_timeout_s": "90", "phone_status": "1"})
        assert "Restart the container" not in resp.text and "Saved." in resp.text
    finally:
        _remove_apprise_handlers()


def test_password_is_kept_when_left_empty_and_cleared_on_request(client, tmp_path, monkeypatch):
    from webui import settings_store
    _settings_file(monkeypatch, tmp_path)
    _stub_apprise(monkeypatch)
    try:
        client.post("/auth/settings", data={"http_password": "s3cret"})
        page = client.post("/auth/settings", data={"http_password": ""}).text
        assert settings_store.load()["http_password"] == "s3cret"
        assert "s3cret" not in page
        client.post("/auth/settings", data={"http_password": "", "clear_http_password": "1"})
        assert settings_store.load()["http_password"] == ""
    finally:
        _remove_apprise_handlers()


def test_yaml_view_masks_secrets_and_lists_env_locked_settings(client, tmp_path, monkeypatch):
    from webui import settings_store
    _settings_file(monkeypatch, tmp_path)
    _stub_apprise(monkeypatch)
    monkeypatch.setenv("EID_UPLOAD", "off")
    try:
        settings_store.save({"http_password": "s3cret"})
        text = client.get("/auth/settings/yaml").text
        assert "s3cret" not in text and "********" in text
        assert "eid_upload: set by EID_UPLOAD" in text
        # Saving the masked value back keeps the real password.
        client.post("/auth/settings/yaml", data={"yaml_text": "http_password: '********'\nlocate_timeout_s: 70\n"})
        assert settings_store.load()["http_password"] == "s3cret"
        assert settings_store.load()["locate_timeout_s"] == 70
    finally:
        _remove_apprise_handlers()


def test_app_settings_form_hides_apprise_tokens_until_shown(client, tmp_path, monkeypatch):
    """The Apprise URLs carry tokens: the form shows only their schemes, with
    the real box hidden (still posted) until Show is clicked."""
    monkeypatch.delenv("APPRISE_URLS", raising=False)
    from webui import config

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "APP_SETTINGS_PATH", tmp_path / "config.yaml")
    _stub_apprise(monkeypatch)

    client.post("/auth/settings/yaml", data={"yaml_text": "apprise_urls: gotify://g.example/Tok3n, json://h.example/x\n"})
    resp = client.get("/auth/settings")
    assert "<code>gotify://••••••, json://••••••</code>" in resp.text
    assert 'name="apprise_urls" rows="3" class="url-input"\n                hidden' in resp.text
    assert "Tok3n</code>" not in resp.text


def test_app_settings_save_bar_hidden_until_a_change_or_an_answer(client, tmp_path, monkeypatch):
    from webui import config

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "APP_SETTINGS_PATH", tmp_path / "config.yaml")
    _stub_apprise(monkeypatch)

    assert 'aria-label="Save app settings"\n       hidden' in client.get("/auth/settings").text
    saved = client.post("/auth/settings", data={"general_outage_hours": "2"}).text
    assert 'aria-label="Save app settings"\n       hidden' not in saved
    assert "Saved." in saved
