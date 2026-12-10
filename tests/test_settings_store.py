import pytest

from webui import config, settings_registry, settings_store


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "APP_SETTINGS_PATH", tmp_path / "config.yaml")
    monkeypatch.delenv("QUERY_THROTTLE_MAX", raising=False)
    monkeypatch.delenv("QUERY_MIN_SPREAD_S", raising=False)
    return tmp_path / "config.yaml"


def test_defaults_when_nothing_is_set(store):
    settings = settings_store.load()
    assert settings["query_throttle_max"] == 20
    assert settings["locate_timeout_s"] == 60
    assert not store.exists()


def test_file_beats_default_and_env_beats_file(store, monkeypatch):
    settings_store.save({"query_throttle_max": 7, "locate_timeout_s": 90})
    assert settings_store.load()["query_throttle_max"] == 7
    assert settings_registry.effective("locate_timeout_s") == 90

    monkeypatch.setenv("QUERY_THROTTLE_MAX", "3")
    assert settings_store.load()["query_throttle_max"] == 3
    assert settings_registry.env_locked("query_throttle_max")


def test_env_locked_keys_are_never_written(store, monkeypatch):
    monkeypatch.setenv("QUERY_THROTTLE_MAX", "3")
    settings_store.save({"query_throttle_max": 9, "query_throttle_window_s": 30.0})
    stored, _ = settings_registry.read_yaml_dict(store)
    assert "query_throttle_max" not in stored
    assert stored["query_throttle_window_s"] == 30.0


def test_values_equal_to_the_default_are_dropped(store):
    settings_store.save({"locate_timeout_s": 90})
    settings_store.save({"locate_timeout_s": 60})
    stored, _ = settings_registry.read_yaml_dict(store)
    assert "locate_timeout_s" not in stored


def test_save_reports_changed_restart_settings(store):
    assert settings_store.save({"locate_timeout_s": 90, "query_throttle_max": 4}) == ["Locate timeout (s)"]


@pytest.mark.parametrize("env,value,expected", [
    ("HTTPS_ENABLED", "yes", True), ("HTTPS_ENABLED", "0", False),
    ("EID_UPLOAD", "Dry-Run", "dry-run"), ("APPRISE_NOTIFY_LEVEL", "error", "ERROR"),
    ("SEMANTIC_LOCATION_MAP", '{"Home": {"latitude": 1, "longitude": 2}}', {"Home": {"latitude": 1, "longitude": 2}}),
])
def test_env_values_are_parsed_by_type(store, monkeypatch, env, value, expected):
    monkeypatch.setenv(env, value)
    key = next(s.key for s in settings_registry.SETTINGS if s.env == env)
    assert settings_registry.effective(key) == expected


def test_an_unreadable_env_value_falls_back(store, monkeypatch):
    monkeypatch.setenv("LOCATE_TIMEOUT_S", "soon")
    assert settings_registry.effective("locate_timeout_s") == 60


def test_old_nested_lost_contact_is_read(store):
    store.write_text("lost_contact:\n  phone_number: '+41 79'\n  message: Call me\n")
    settings = settings_store.load()
    assert settings["lost_contact_phone_number"] == "+41 79"
    assert settings["lost_contact_message"] == "Call me"


def test_apprise_env_shapes_settings_for_notify_module(store):
    settings_store.save({"apprise_urls": "json://x", "apprise_notify_level": "ERROR"})
    assert settings_store.apprise_env() == {"APPRISE_URLS": "json://x", "APPRISE_NOTIFY_LEVEL": "ERROR"}


def test_load_ignores_a_corrupt_file(store):
    store.write_text("not: valid: yaml: [")
    assert settings_store.load()["query_throttle_max"] == 20


def test_an_empty_env_var_counts_as_unset(store, monkeypatch):
    monkeypatch.setenv("GFMT_TLS_SAN", "")
    settings_store.save({"gfmt_tls_san": "nas.lan"})
    assert not settings_registry.env_locked("gfmt_tls_san")
    assert settings_registry.effective("gfmt_tls_san") == "nas.lan"
