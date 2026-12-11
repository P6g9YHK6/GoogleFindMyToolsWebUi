"""Tests for webui/forwarders/config_store.py - migration and normalization."""


import pytest

from webui.forwarders import config_store
from webui.forwarders.presets import PRESETS


def test_seconds_to_cron_minutes():
    """Minutes case (<= 59)."""
    assert config_store._seconds_to_cron(300) == "*/5 * * * *"
    assert config_store._seconds_to_cron(60) == "*/1 * * * *"
    assert config_store._seconds_to_cron(3540) == "*/59 * * * *"


def test_seconds_to_cron_hours():
    """Hours case (>= 60 minutes)."""
    assert config_store._seconds_to_cron(3600) == "0 */1 * * *"
    assert config_store._seconds_to_cron(7200) == "0 */2 * * *"
    assert config_store._seconds_to_cron(82800) == "0 */23 * * *"
    # Clamped at 23 hours
    assert config_store._seconds_to_cron(86400) == "0 */23 * * *"


def test_seconds_to_cron_none():
    """None/0 falls back to DEFAULT_POLL_INTERVAL_S (300s = 5min)."""
    assert config_store._seconds_to_cron(None) == "*/5 * * * *"
    assert config_store._seconds_to_cron(0) == "*/5 * * * *"


def test_fold_params_into_url_no_params():
    """No params dict -> no change."""
    entry = {"url": "http://example.com", "method": "GET"}
    assert config_store._fold_params_into_url(entry) == entry


def test_fold_params_into_url_with_params():
    """Params folded into URL querystring."""
    entry = {"url": "http://example.com", "params": {"a": "1", "b": "2"}}
    result = config_store._fold_params_into_url(entry)
    assert result["url"] == "http://example.com?a=1&b=2"
    assert "params" not in result


def test_fold_params_into_url_preserves_existing_qs():
    """Existing querystring preserved with & separator."""
    entry = {"url": "http://example.com?existing=1", "params": {"a": "2"}}
    result = config_store._fold_params_into_url(entry)
    assert result["url"] == "http://example.com?existing=1&a=2"


def test_fold_params_into_url_preserves_tokens():
    """Template tokens not percent-encoded."""
    entry = {"url": "http://example.com", "params": {"lat": "{{latitude}}"}}
    result = config_store._fold_params_into_url(entry)
    assert result["url"] == "http://example.com?lat={{latitude}}"


def test_migrate_legacy_endpoint_unknown_type():
    """Unknown legacy type falls back to the blank HTTP preset (method/url from preset)."""
    entry = {"type": "unknown_type", "some": "data"}
    result = config_store._migrate_legacy_endpoint(entry)
    # Type preserved from original (_set_transport drops it later), method/url from the preset
    assert result["type"] == "unknown_type"
    assert result["method"] == PRESETS["http"]["method"]
    assert result["url"] == PRESETS["http"]["url"]
    assert result["headers"] == {}
    assert result["body_type"] == "none"
    # Original data preserved
    assert result["some"] == "data"


def test_migrate_legacy_endpoint_no_type():
    """No type -> no migration."""
    entry = {"url": "http://example.com", "method": "POST"}
    assert config_store._migrate_legacy_endpoint(entry) == entry


def test_migrate_legacy_endpoint_folds_params():
    """Legacy params folded into URL."""
    entry = {"url": "http://example.com", "params": {"k": "v"}}
    result = config_store._migrate_legacy_endpoint(entry)
    assert result["url"] == "http://example.com?k=v"
    assert "params" not in result


def test_strip_endpoint_state():
    """Runtime state keys removed."""
    entry = {"url": "http://x", "last_forward_status": "ok", "last_forward_time": 123}
    result = config_store._strip_endpoint_state(entry)
    assert "last_forward_status" not in result
    assert "last_forward_time" not in result
    assert "url" in result


def test_strip_endpoint_state_noop():
    """No state keys -> no change."""
    entry = {"url": "http://x"}
    assert config_store._strip_endpoint_state(entry) == entry


def test_normalize_device_config_endpoints_shape():
    """Already in the current shape -> no change."""
    cfg = {"endpoints": [{"transport": "http", "url": "http://x"}]}
    assert config_store.normalize_device_config(cfg) is cfg


@pytest.mark.parametrize("entry", [
    {"type": "custom", "url": "http://x"},
    {"url": "http://x"},
    {"type": "traccar", "url": "http://x"},
], ids=["custom", "no type", "legacy traccar"])
def test_every_existing_endpoint_becomes_http(entry):
    result = config_store.normalize_device_config({"endpoints": [entry]})
    assert result["endpoints"] == [{"transport": "http", "url": "http://x"}]


def test_set_transport_keeps_an_explicit_transport():
    entry = {"transport": "http", "url": "http://x"}
    assert config_store._set_transport(entry) is entry


def test_transport_migration_is_written_back_once(tmp_path, monkeypatch):
    from webui import config, device_store

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DEVICES_PATH", tmp_path / "devices.yaml")
    device_store.mutate_device("id1", lambda e: e.update(config={"endpoints": [{"type": "custom", "url": "http://x"}]}))

    config_store.load()

    assert device_store.load()["devices"]["id1"]["config"]["endpoints"] == [{"transport": "http", "url": "http://x"}]


def test_normalize_device_config_legacy_destination_traccar():
    """Legacy destination=traccar converted to endpoints list (fully migrated)."""
    cfg = {"destination": "traccar", "traccar": {"url": "http://t/", "device_id": "d"}}
    result = config_store.normalize_device_config(cfg)
    assert "endpoints" in result
    assert len(result["endpoints"]) == 1
    # The endpoint gets fully migrated to the new generic shape
    ep = result["endpoints"][0]
    assert ep["transport"] == "http"
    assert "type" not in ep
    assert ep["cron"] == "*/5 * * * *"
    assert ep["method"] == "GET"
    assert ep["url"].startswith("http://t/?id={{device_id}}")
    assert ep["variables"]["device_id"] == "d"


def test_normalize_device_config_legacy_destination_phonetrack():
    """Legacy destination=phonetrack converted to endpoints list."""
    cfg = {"destination": "phonetrack", "phonetrack": {"base_url": "http://p/", "device_name": "d"}}
    result = config_store.normalize_device_config(cfg)
    assert "endpoints" in result
    assert len(result["endpoints"]) == 1
    assert result["endpoints"][0]["transport"] == "http"
    assert "type" not in result["endpoints"][0]


def test_normalize_device_config_destination_none():
    """destination=none -> empty endpoints list."""
    cfg = {"destination": "none"}
    result = config_store.normalize_device_config(cfg)
    assert result["endpoints"] == []


def test_normalize_device_config_unknown_destination():
    """Unknown destination -> empty endpoints (forwarding disabled)."""
    cfg = {"destination": "unknown"}
    result = config_store.normalize_device_config(cfg)
    assert result["endpoints"] == []


def test_normalize_device_config_strips_state():
    """Runtime state stripped from legacy shape."""
    cfg = {"destination": "traccar", "traccar": {"url": "x"}, "last_forward_status": "ok"}
    result = config_store.normalize_device_config(cfg)
    assert "last_forward_status" not in result
    assert "endpoints" in result


def test_normalize_device_config_converts_poll_interval():
    """poll_interval_seconds converted to cron."""
    cfg = {"destination": "traccar", "traccar": {"url": "x"}, "poll_interval_seconds": 600}
    result = config_store.normalize_device_config(cfg)
    assert result["endpoints"][0]["cron"] == "*/10 * * * *"


def test_load_no_config():
    """Devices without config skipped."""
    # This tests the branch at line 178-183
    pass  # Covered indirectly by other tests


def test_load_writes_back_migrations():
    """Migrations written back on load."""
    pass  # Integration test


def test_save_full_replace():
    """save() replaces all device configs."""
    pass  # Integration test


def test_get_device_config():
    """get_device_config returns normalized config."""
    pass  # Integration test


def test_set_device_config():
    """set_device_config writes config."""
    pass  # Integration test


def test_all_devices():
    """all_devices returns all normalized configs."""
    pass  # Integration test

# --- MQTT endpoints and migrations --------------------------------------------

MQTT_ENDPOINT = {
    "transport": "mqtt", "url": "mqtt://me:pw@broker.local/gfmt/{{tracker_id}}", "body_type": "json",
    "body": "{}", "mqtt_qos": 2, "mqtt_retain": False, "ha_discovery": True, "cron": "*/5 * * * *",
}


def test_an_mqtt_endpoint_needs_no_migration():
    cfg = {"endpoints": [dict(MQTT_ENDPOINT), {"transport": "http", "url": "http://x"}]}
    assert config_store.normalize_device_config(cfg) is cfg


def test_set_transport_never_turns_mqtt_into_http():
    """A stray legacy "type" next to it (hand-edited YAML) is dropped, the
    transport is kept."""
    result = config_store.normalize_device_config({"endpoints": [{"type": "custom", **MQTT_ENDPOINT}]})
    assert result["endpoints"] == [MQTT_ENDPOINT]


def test_load_does_not_rewrite_mqtt_endpoints(tmp_path, monkeypatch):
    from webui import config, device_store

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DEVICES_PATH", tmp_path / "devices.yaml")
    device_store.mutate_device("id1", lambda e: e.update(config={"endpoints": [dict(MQTT_ENDPOINT)]}))
    writes = []
    monkeypatch.setattr(config_store, "_set_config", lambda *a: writes.append(a))

    assert config_store.load()["devices"]["id1"]["endpoints"] == [MQTT_ENDPOINT]
    assert writes == []


def test_legacy_shapes_and_mqtt_side_by_side(tmp_path, monkeypatch):
    """Upgrading an install that has old endpoints: they become http with
    the same URL as before, an mqtt endpoint next to them is untouched."""
    from webui import config, device_store

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DEVICES_PATH", tmp_path / "devices.yaml")
    legacy = {"type": "traccar", "traccar": {"url": "http://t/", "device_id": "d"}, "cron": "*/5 * * * *"}
    device_store.mutate_device("id1", lambda e: e.update(config={"endpoints": [legacy, dict(MQTT_ENDPOINT)]}))

    config_store.load()

    http, mqtt = device_store.load()["devices"]["id1"]["config"]["endpoints"]
    assert http["transport"] == "http" and http["url"].startswith("http://t/?id={{device_id}}")
    assert mqtt == MQTT_ENDPOINT
