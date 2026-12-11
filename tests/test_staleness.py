import logging

from webui import config, device_location_store, settings_store, staleness
from webui.forwarders import config_store, latest_values_store

CANONIC_ID = "dev-1"


def _use_tmp_stores(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DEVICES_PATH", tmp_path / "devices.yaml")
    monkeypatch.setattr(config, "FORWARDING_CONFIG_LEGACY_JSON_PATH", tmp_path / "forwarding_config.json")
    monkeypatch.setattr(config, "APP_SETTINGS_PATH", tmp_path / "config.yaml")
    monkeypatch.setattr(staleness, "_general_outage_active", False)


def _set_fix(now: int, age_s: int):
    device_location_store.set_last_location(
        CANONIC_ID, [{"is_semantic": False, "latitude": 1.0, "longitude": 2.0, "time": now - age_s}], fetched_at=now,
    )


# --- compute_status -----------------------------------------------------

def test_compute_status_fresh_within_threshold(tmp_path, monkeypatch):
    _use_tmp_stores(tmp_path, monkeypatch)
    now = 1_700_000_000
    _set_fix(now, age_s=60)

    status = staleness.compute_status(CANONIC_ID, {"enabled": True, "threshold_s": 3600}, now=now)
    assert status == {
        "enabled": True, "muted": False, "threshold_s": 3600,
        "last_fix_time": now - 60, "age_s": 60, "has_data": True, "is_stale": False,
    }


def test_compute_status_stale_past_threshold(tmp_path, monkeypatch):
    _use_tmp_stores(tmp_path, monkeypatch)
    now = 1_700_000_000
    _set_fix(now, age_s=7200)

    status = staleness.compute_status(CANONIC_ID, {"enabled": True, "threshold_s": 3600}, now=now)
    assert status["is_stale"] is True


def test_compute_status_no_data_yet_is_never_stale(tmp_path, monkeypatch):
    _use_tmp_stores(tmp_path, monkeypatch)

    status = staleness.compute_status("never-located", {"enabled": True, "threshold_s": 3600})
    assert status["has_data"] is False
    assert status["is_stale"] is False


def test_compute_status_disabled_is_never_stale_even_if_old(tmp_path, monkeypatch):
    _use_tmp_stores(tmp_path, monkeypatch)
    now = 1_700_000_000
    _set_fix(now, age_s=999999)

    status = staleness.compute_status(CANONIC_ID, {"enabled": False, "threshold_s": 3600}, now=now)
    assert status["is_stale"] is False


def test_compute_status_no_threshold_set_is_never_stale(tmp_path, monkeypatch):
    _use_tmp_stores(tmp_path, monkeypatch)
    now = 1_700_000_000
    _set_fix(now, age_s=999999)

    status = staleness.compute_status(CANONIC_ID, {"enabled": True, "threshold_s": None}, now=now)
    assert status["is_stale"] is False


# --- sweep_once -----------------------------------------------------------

def _configure_device(canonic_id=CANONIC_ID, **overrides):
    config_store.set_device_config(canonic_id, {"display_name": "", "google_name": "My Tag", "endpoints": []})
    cfg = {**staleness.default_staleness(), "enabled": True, "threshold_s": 3600, **overrides}
    latest_values_store.set_device_staleness(canonic_id, cfg)
    return cfg


def test_sweep_fires_once_when_crossing_threshold(tmp_path, monkeypatch, caplog):
    _use_tmp_stores(tmp_path, monkeypatch)
    now = 1_700_000_000
    _configure_device()
    _set_fix(now, age_s=7200)

    with caplog.at_level(logging.WARNING, logger="webui.staleness"):
        staleness.sweep_once(now=now)
    assert any("My Tag" in r.message for r in caplog.records)

    cfg = latest_values_store.get_device_staleness(CANONIC_ID)
    assert cfg["alert_active"] is True
    assert cfg["last_alert_sent_at"] == now


def test_sweep_does_not_repeat_when_repeat_is_off(tmp_path, monkeypatch, caplog):
    _use_tmp_stores(tmp_path, monkeypatch)
    now = 1_700_000_000
    _configure_device(repeat_s=None)
    _set_fix(now, age_s=7200)
    staleness.sweep_once(now=now)

    caplog.clear()
    with caplog.at_level(logging.WARNING, logger="webui.staleness"):
        staleness.sweep_once(now=now + 3600)  # still stale, an hour later
    assert caplog.records == []


def test_sweep_repeats_after_the_configured_interval(tmp_path, monkeypatch, caplog):
    _use_tmp_stores(tmp_path, monkeypatch)
    now = 1_700_000_000
    _configure_device(repeat_s=1800)
    _set_fix(now, age_s=7200)
    staleness.sweep_once(now=now)

    caplog.clear()
    with caplog.at_level(logging.WARNING, logger="webui.staleness"):
        staleness.sweep_once(now=now + 1800)  # exactly one repeat interval later
    assert any("My Tag" in r.message for r in caplog.records)


def test_sweep_sends_recovery_notice_once_fix_is_fresh_again(tmp_path, monkeypatch, caplog):
    _use_tmp_stores(tmp_path, monkeypatch)
    now = 1_700_000_000
    _configure_device()
    _set_fix(now, age_s=7200)
    staleness.sweep_once(now=now)

    _set_fix(now + 10, age_s=0)  # a fresh fix comes in
    caplog.clear()
    with caplog.at_level(logging.WARNING, logger="webui.staleness"):
        staleness.sweep_once(now=now + 10)
    assert any("reporting again" in r.message for r in caplog.records)

    cfg = latest_values_store.get_device_staleness(CANONIC_ID)
    assert cfg["alert_active"] is False


def test_sweep_does_not_flap_when_a_fetch_drops_the_recent_report(tmp_path, monkeypatch, caplog):
    """Reproduces what Google does in practice: a fetch with today's fix,
    then one with only a week-old fix, then today's again. Neither of the
    last two should log a stale alert or a recovery notice."""
    _use_tmp_stores(tmp_path, monkeypatch)
    now = 1_700_000_000
    _configure_device()
    fresh = {"is_semantic": False, "latitude": 1.0, "longitude": 2.0, "time": now - 60}
    old = {"is_semantic": False, "latitude": 1.0, "longitude": 2.0, "time": now - 8 * 86400}

    with caplog.at_level(logging.WARNING, logger="webui.staleness"):
        device_location_store.set_last_location(CANONIC_ID, [fresh, old], fetched_at=now)
        staleness.sweep_once(now=now)
        device_location_store.set_last_location(CANONIC_ID, [old], fetched_at=now + 300)
        staleness.sweep_once(now=now + 300)
        device_location_store.set_last_location(CANONIC_ID, [fresh, old], fetched_at=now + 600)
        staleness.sweep_once(now=now + 600)
    assert caplog.records == []
    assert latest_values_store.get_device_staleness(CANONIC_ID)["alert_active"] is False


def test_sweep_skips_muted_devices_entirely(tmp_path, monkeypatch, caplog):
    _use_tmp_stores(tmp_path, monkeypatch)
    now = 1_700_000_000
    _configure_device(muted=True)
    _set_fix(now, age_s=7200)

    with caplog.at_level(logging.WARNING, logger="webui.staleness"):
        staleness.sweep_once(now=now)
    assert caplog.records == []


def test_sweep_skips_devices_not_opted_in(tmp_path, monkeypatch, caplog):
    _use_tmp_stores(tmp_path, monkeypatch)
    now = 1_700_000_000
    _configure_device(enabled=False)
    _set_fix(now, age_s=7200)

    with caplog.at_level(logging.WARNING, logger="webui.staleness"):
        staleness.sweep_once(now=now)
    assert caplog.records == []


def test_sweep_skips_a_device_with_endpoints_even_if_stale(tmp_path, monkeypatch, caplog):
    """A device with forwarding endpoints gets check_device() called inline
    on every one of webui/scheduler.py's own poll ticks instead - sweep_once
    must leave it alone, or the two would duplicate each other's work (and
    duplicate alerts)."""
    _use_tmp_stores(tmp_path, monkeypatch)
    now = 1_700_000_000
    config_store.set_device_config(CANONIC_ID, {
        "display_name": "", "google_name": "My Tag",
        "endpoints": [{"method": "GET", "url": "http://x/", "cron": "*/5 * * * *"}],
    })
    cfg = {**staleness.default_staleness(), "enabled": True, "threshold_s": 3600}
    latest_values_store.set_device_staleness(CANONIC_ID, cfg)
    _set_fix(now, age_s=7200)

    with caplog.at_level(logging.WARNING, logger="webui.staleness"):
        staleness.sweep_once(now=now)
    assert caplog.records == []
    assert latest_values_store.get_device_staleness(CANONIC_ID)["alert_active"] is False


# --- check_general_outage -------------------------------------------------

def _polled_device(canonic_id, name, age_s, now):
    config_store.set_device_config(canonic_id, {
        "display_name": "", "google_name": name,
        "endpoints": [{"method": "GET", "url": "http://x/", "cron": "*/5 * * * *"}],
    })
    device_location_store.set_last_location(
        canonic_id, [{"is_semantic": False, "latitude": 1.0, "longitude": 2.0, "time": now - age_s}], fetched_at=now,
    )


def _set_outage_hours(hours):
    settings_store.save({**settings_store.load(), "general_outage_hours": hours})


def _outage_warnings(caplog):
    return [r for r in caplog.records if "outage" in r.message]


def test_general_outage_fires_once_and_recovers(tmp_path, monkeypatch, caplog):
    _use_tmp_stores(tmp_path, monkeypatch)
    now = 1_700_000_000
    _set_outage_hours(24)
    _polled_device("a", "Keys", 30 * 3600, now)
    _polled_device("b", "Wallet", 26 * 3600, now)

    with caplog.at_level(logging.WARNING, logger="webui.staleness"):
        staleness.check_general_outage(now=now)
        staleness.check_general_outage(now=now + 3600)
    warnings = _outage_warnings(caplog)
    assert len(warnings) == 1
    assert "Wallet" in warnings[0].message  # the most recent one is named

    caplog.clear()
    _polled_device("b", "Wallet", 0, now + 7200)
    with caplog.at_level(logging.WARNING, logger="webui.staleness"):
        staleness.check_general_outage(now=now + 7200)
    assert len(caplog.records) == 1
    assert "reporting again" in caplog.records[0].message


def test_general_outage_one_fresh_device_is_not_an_outage(tmp_path, monkeypatch, caplog):
    _use_tmp_stores(tmp_path, monkeypatch)
    now = 1_700_000_000
    _set_outage_hours(24)
    _polled_device("a", "Keys", 30 * 3600, now)
    _polled_device("b", "Wallet", 3600, now)

    with caplog.at_level(logging.WARNING, logger="webui.staleness"):
        staleness.check_general_outage(now=now)
    assert caplog.records == []


def test_general_outage_off_by_default(tmp_path, monkeypatch, caplog):
    _use_tmp_stores(tmp_path, monkeypatch)
    now = 1_700_000_000
    _polled_device("a", "Keys", 999 * 3600, now)

    with caplog.at_level(logging.WARNING, logger="webui.staleness"):
        staleness.check_general_outage(now=now)
    assert caplog.records == []


def test_general_outage_ignores_devices_that_are_never_polled(tmp_path, monkeypatch, caplog):
    _use_tmp_stores(tmp_path, monkeypatch)
    now = 1_700_000_000
    _set_outage_hours(24)
    config_store.set_device_config(CANONIC_ID, {"display_name": "", "google_name": "My Tag", "endpoints": []})
    _set_fix(now, age_s=999 * 3600)

    with caplog.at_level(logging.WARNING, logger="webui.staleness"):
        staleness.check_general_outage(now=now)
    assert caplog.records == []


def test_general_outage_needs_at_least_one_fix(tmp_path, monkeypatch, caplog):
    _use_tmp_stores(tmp_path, monkeypatch)
    _set_outage_hours(24)
    config_store.set_device_config("a", {
        "display_name": "", "google_name": "Keys",
        "endpoints": [{"method": "GET", "url": "http://x/", "cron": "*/5 * * * *"}],
    })

    with caplog.at_level(logging.WARNING, logger="webui.staleness"):
        staleness.check_general_outage(now=1_700_000_000)
    assert caplog.records == []


def test_sweep_once_runs_the_general_outage_check(tmp_path, monkeypatch, caplog):
    _use_tmp_stores(tmp_path, monkeypatch)
    now = 1_700_000_000
    _set_outage_hours(24)
    _polled_device("a", "Keys", 30 * 3600, now)

    with caplog.at_level(logging.WARNING, logger="webui.staleness"):
        staleness.sweep_once(now=now)
    assert len(_outage_warnings(caplog)) == 1


# --- latest_values_store plumbing -----------------------------------------

def test_device_staleness_round_trips(tmp_path, monkeypatch):
    _use_tmp_stores(tmp_path, monkeypatch)
    assert latest_values_store.get_device_staleness(CANONIC_ID) == {}

    latest_values_store.set_device_staleness(CANONIC_ID, {"enabled": True, "threshold_s": 3600})
    assert latest_values_store.get_device_staleness(CANONIC_ID) == {"enabled": True, "threshold_s": 3600}


def test_device_staleness_does_not_collide_with_endpoint_urls(tmp_path, monkeypatch):
    _use_tmp_stores(tmp_path, monkeypatch)
    latest_values_store.set_endpoint_state(CANONIC_ID, "https://example.com/log", {"last_forward_status": "ok"})
    latest_values_store.set_device_staleness(CANONIC_ID, {"enabled": True})

    assert latest_values_store.get_endpoint_state(CANONIC_ID, "https://example.com/log") == {"last_forward_status": "ok"}
    assert latest_values_store.get_device_staleness(CANONIC_ID) == {"enabled": True}


def test_prune_to_urls_preserves_staleness_state(tmp_path, monkeypatch):
    _use_tmp_stores(tmp_path, monkeypatch)
    latest_values_store.set_endpoint_state(CANONIC_ID, "https://old.example", {"last_forward_status": "ok"})
    latest_values_store.set_device_staleness(CANONIC_ID, {"enabled": True, "threshold_s": 3600})

    # Simulate a Settings-page save that removed the old endpoint entirely.
    latest_values_store.prune_to_urls(CANONIC_ID, set())

    assert latest_values_store.get_endpoint_state(CANONIC_ID, "https://old.example") == {}
    assert latest_values_store.get_device_staleness(CANONIC_ID) == {"enabled": True, "threshold_s": 3600}
