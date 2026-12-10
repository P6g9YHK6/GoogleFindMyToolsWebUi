import pytest


@pytest.fixture(autouse=True)
def _isolated_paths(tmp_path, monkeypatch):
    """Every test in this file gets its own forward.log/system.log/
    forwarding.yaml, so entries from other test modules (or each other)
    never leak into these assertions - see tests/test_logs.py for the same
    pattern."""
    from webui import config

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "FORWARD_LOG_PATH", tmp_path / "forward.log")
    monkeypatch.setattr(config, "SYSTEM_LOG_PATH", tmp_path / "system.log")
    monkeypatch.setattr(config, "DEVICES_PATH", tmp_path / "devices.yaml")


def test_metrics_exposes_prometheus_text_format(client, monkeypatch):
    from webui.routers import metrics

    monkeypatch.setattr(metrics, "is_logged_in", lambda: True)

    resp = client.get("/metrics")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/plain")
    assert "gfmt_uptime_seconds" in resp.text
    assert "gfmt_logged_in 1" in resp.text


def test_metrics_counts_forward_log_entries_by_outcome(client):
    from webui.forwarders import log_store

    log_store.append("id1", "Test Device", "custom", "GET http://x/", "ok", "{}")
    log_store.append("id1", "Test Device", "custom", "GET http://x/", "error: boom", "{}")
    log_store.append("id1", "Test Device", "custom", "GET http://x/", "skipped: moved less than 50m", "{}")

    resp = client.get("/metrics")
    assert 'gfmt_forward_log_entries{status="ok"} 1' in resp.text
    assert 'gfmt_forward_log_entries{status="error"} 1' in resp.text
    assert 'gfmt_forward_log_entries{status="skipped"} 1' in resp.text


def test_metrics_counts_system_log_entries_by_level(client):
    from webui import system_log_store

    system_log_store.append("WARNING", "webui.test", "something went wrong", 1)

    resp = client.get("/metrics")
    assert 'gfmt_system_log_entries{level="warning"} 1' in resp.text


def test_metrics_counts_configured_devices_and_endpoints(client):
    from webui.forwarders import config_store

    config_store.set_device_config("dev-1", {
        "display_name": "Dev 1",
        "endpoints": [
            {"type": "custom", "method": "GET", "url": "http://a/"},
            {"type": "custom", "method": "GET", "url": "http://b/"},
        ],
    })

    resp = client.get("/metrics")
    assert "gfmt_devices_configured 1" in resp.text
    assert "gfmt_forwarding_endpoints_configured 2" in resp.text


def test_per_device_and_endpoint_metrics(client):
    from webui import crypto_status, device_location_store, device_stats, device_store
    from webui.forwarders import latest_values_store

    device_store.mutate_device("dev-m", lambda e: e.update({"config": {
        "display_name": 'Keys "home"', "endpoints": [{"url": "https://t.invalid/x", "alias": "Traccar"}],
    }}))
    device_location_store.set_last_location("dev-m", [
        {"latitude": 1.0, "longitude": 2.0, "time": 1000, "accuracy": 12, "battery_pct": 40},
    ], 1100)
    device_stats.record_result("dev-m", [{"status": "CROWDSOURCED", "is_own_report": False}])
    crypto_status.record_ok("dev-m", "Keys")
    latest_values_store.set_endpoint_state("dev-m", "https://t.invalid/x", {"last_forward_status": "ok", "last_forward_time": 1200})

    text = client.get("/metrics").text
    device = 'device="Keys \\"home\\"",id="dev-m"'
    assert f"gfmt_device_last_fix_timestamp_seconds{{{device}}} 1000" in text
    assert f"gfmt_device_last_fix_accuracy_meters{{{device}}} 12" in text
    assert f"gfmt_device_last_polled_timestamp_seconds{{{device}}} 1100" in text
    assert f"gfmt_device_battery_percent{{{device}}} 40" in text
    assert f'gfmt_device_locates_total{{{device},result="locates"}} 1' in text
    assert f'gfmt_device_reports_total{{{device},kind="crowdsourced"}} 1' in text
    assert f"gfmt_device_encryption_ok{{{device}}} 1" in text
    assert f'gfmt_endpoint_last_forward_ok{{{device},endpoint="Traccar"}} 1' in text
    assert f'gfmt_endpoint_last_forward_timestamp_seconds{{{device},endpoint="Traccar"}} 1200' in text
    assert "gfmt_build_info{" in text
    assert "gfmt_apple_signed_in 0" in text
