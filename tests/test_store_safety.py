"""Nothing saved may be lost: not to a damaged file, not to a full disk, not
to two writes at the same time."""

import errno
import json
import threading

import pytest
import yaml

from Auth import token_cache
from webui import config, device_store, settings_registry, yaml_io
from webui.yaml_io import StoreUnreadable


@pytest.fixture
def data(monkeypatch, tmp_path):
    for name in ("DEVICES_PATH", "FORWARDING_CONFIG_PATH", "FORWARDING_CONFIG_LEGACY_JSON_PATH", "DEVICE_LOCATIONS_PATH",
                 "LATEST_VALUES_PATH", "APP_SETTINGS_PATH", "SYSTEM_LOG_PATH"):
        monkeypatch.setattr(config, name, tmp_path / getattr(config, name).name)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setenv("GFMT_SECRETS_DIR", str(tmp_path))
    monkeypatch.setattr(device_store, "_last_load_ok", True)
    yield tmp_path
    token_cache._last_load_ok = True


def _write_devices():
    device_store.mutate_device("new", lambda entry: entry.update(config={"endpoints": []}))


def _write_settings():
    settings_registry.save({"locate_timeout_s": 90})


def _write_credentials():
    token_cache.set_cached_value("username", "someone")


STORES = [
    ("devices.yaml", _write_devices, {"devices": {"a": {"config": {"display_name": "Bike", "endpoints": []}}}}),
    ("config.yaml", _write_settings, {"http_user": "me", "http_password": "secret", "locate_concurrency": 3}),
    ("auth.yaml", _write_credentials, {"aas_token": "tok", "apple_key_x": "private"}),
]
BROKEN = {
    "cut off": lambda text: text[: len(text) // 2] + ': [',
    "not a mapping": lambda text: "- a\n- b\n",
    "not text": lambda text: text + "\udcff",
}


@pytest.mark.parametrize("how", BROKEN)
@pytest.mark.parametrize("name, write, content", STORES, ids=[s[0] for s in STORES])
def test_a_damaged_file_is_never_written_over(data, name, write, content, how):
    path = data / name
    path.write_bytes(BROKEN[how](yaml.safe_dump(content)).encode("utf-8", "surrogateescape"))
    before = path.read_bytes()
    with pytest.raises(StoreUnreadable, match=name):
        write()
    assert path.read_bytes() == before


@pytest.mark.parametrize("name, write, content", STORES, ids=[s[0] for s in STORES])
def test_a_repaired_file_can_be_written_again(data, name, write, content):
    path = data / name
    path.write_text("a: [")
    with pytest.raises(StoreUnreadable):
        write()
    path.write_text(yaml.safe_dump(content))
    write()
    saved = yaml.safe_load(path.read_text())
    assert content.items() <= saved.items() or set(content["devices"]) < set(saved["devices"])


@pytest.mark.parametrize("name, write, content", STORES, ids=[s[0] for s in STORES])
def test_a_full_disk_leaves_the_old_file(data, monkeypatch, name, write, content):
    path = data / name
    path.write_text(yaml.safe_dump(content))
    before = path.read_bytes()

    def full(_fd):
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(yaml_io.os, "fsync", full)
    with pytest.raises(OSError, match="No space"):
        write()
    assert path.read_bytes() == before
    assert [p.name for p in data.iterdir()] == [name]


def test_a_file_mounted_on_its_own_is_written_in_place(data, monkeypatch):
    path = data / "auth.yaml"

    def busy(self, target):
        raise OSError(errno.EBUSY, "Device or resource busy")

    monkeypatch.setattr(yaml_io.Path, "replace", busy)
    token_cache.set_cached_value("username", "someone")
    assert yaml.safe_load(path.read_text()) == {"username": "someone"}


def test_a_linked_file_stays_a_link(data, tmp_path_factory):
    real = tmp_path_factory.mktemp("elsewhere") / "auth.yaml"
    real.write_text("aas_token: tok\n")
    (data / "auth.yaml").symlink_to(real)
    token_cache.set_cached_value("username", "someone")
    assert (data / "auth.yaml").is_symlink()
    assert yaml.safe_load(real.read_text()) == {"aas_token": "tok", "username": "someone"}


@pytest.mark.parametrize("name, write", [("auth.yaml", _write_credentials), ("config.yaml", _write_settings)])
def test_files_with_credentials_are_private(data, name, write):
    write()
    assert (data / name).stat().st_mode & 0o077 == 0


def test_clearing_credentials_never_costs_the_apple_keys(data):
    (data / "auth.yaml").write_text("aas_token: tok\napple_key_x: private\nbroken: [")
    with pytest.raises(StoreUnreadable):
        token_cache.clear_all_cached_values()
    assert "apple_key_x: private" in (data / "auth.yaml").read_text()


def test_credentials_saved_at_the_same_time_all_stay(data):
    start = threading.Barrier(20)

    def save(n):
        start.wait()
        token_cache.set_cached_value(f"key{n}", n + 1)

    threads = [threading.Thread(target=save, args=(n,)) for n in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert yaml.safe_load((data / "auth.yaml").read_text()) == {f"key{n}": n + 1 for n in range(20)}


def test_encrypted_credentials_without_the_key_count_as_missing(data, monkeypatch):
    monkeypatch.setenv("SECRETS_ENCRYPTION_KEY", "a key")
    token_cache.set_cached_value("aas_token", "tok")
    monkeypatch.delenv("SECRETS_ENCRYPTION_KEY")
    assert token_cache.get_cached_value("aas_token") is None


@pytest.mark.parametrize("broken", ["forwarding.yaml", "device_locations.yaml", "latest_values.yaml"])
def test_old_files_are_only_replaced_once_all_of_them_can_be_read(data, broken):
    good = {
        "forwarding.yaml": {"devices": {"a": {"display_name": "Bike", "endpoints": []}}},
        "device_locations.yaml": {"a": {"locations": [], "fetched_at": 1}},
        "latest_values.yaml": {"a": {"http://x/": {"last_forward_status": "ok"}}},
    }
    for name, content in good.items():
        (data / name).write_text("a: [" if name == broken else yaml.safe_dump(content))
    device_store.load()
    assert not device_store.last_load_ok()
    assert not (data / "devices.yaml").exists()
    with pytest.raises(StoreUnreadable):
        _write_devices()

    (data / broken).write_text(yaml.safe_dump(good[broken]))
    entry = device_store.load()["devices"]["a"]
    assert entry == {"config": good["forwarding.yaml"]["devices"]["a"], "location": good["device_locations.yaml"]["a"],
                     "endpoint_state": good["latest_values.yaml"]["a"]}
    assert (data / "devices.yaml").exists()


def test_the_oldest_json_format_still_comes_over(data):
    (data / "forwarding_config.json").write_text(json.dumps({"devices": {"a": {"destination": "none"}}}))
    assert device_store.load()["devices"] == {"a": {"config": {"destination": "none"}}}
    assert (data / "devices.yaml").exists()


def test_the_page_says_why_nothing_was_saved(client, data):
    (data / "config.yaml").write_text("a: [")
    resp = client.post("/auth/settings/account/apple", data={"apple_anisette_url": ""})
    assert resp.status_code == 503
    assert "config.yaml can't be read" in resp.text
    health = client.get("/health")
    assert health.status_code == 503
    assert "config.yaml failed to load" in health.json()["problems"]


def test_a_broken_file_with_a_password_in_it_keeps_the_ui_locked(client, data, monkeypatch):
    (data / "config.yaml").write_text("http_user: me\nhttp_password: secret\nbroken: [")
    assert settings_registry.password_unknown()
    monkeypatch.setattr(config, "PASSWORD_UNKNOWN", settings_registry.password_unknown())
    assert client.get("/").status_code == 503
    assert "locked" in client.get("/auth").text
    assert client.get("/health").status_code != 200

    (data / "config.yaml").write_text("broken: [")
    assert not settings_registry.password_unknown()


def test_logging_survives_a_log_that_cant_be_written(data, monkeypatch, caplog):
    import logging

    from webui import log_capture, system_log_store

    def full(**_kwargs):
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(logging, "raiseExceptions", False)
    handler = log_capture.configure_log_capture()
    try:
        monkeypatch.setattr(system_log_store, "append", full)
        logging.getLogger("webui.test").warning("still fine")
    finally:
        logging.getLogger().removeHandler(handler)


def test_one_bad_byte_doesnt_hide_the_log(data):
    from webui import system_log_store
    (data / "system.log").write_bytes(b"1\tINFO\tx\tbad \xff byte\n2\tINFO\tx\tfine\n")
    assert [e["message"] for e in system_log_store.recent_entries()] == ["fine", "bad \ufffd byte"]


def test_a_mistyped_environment_value_is_logged(monkeypatch, caplog):
    monkeypatch.setenv("LOCATE_CONCURRENCY", "five")
    settings_registry._warned_env.clear()
    for _ in range(2):
        assert settings_registry.effective("locate_concurrency") == 5
    assert [r.getMessage() for r in caplog.records if "LOCATE_CONCURRENCY" in r.getMessage()] == [
        "LOCATE_CONCURRENCY='five' isn't a valid value and is ignored (expected: int)"]
