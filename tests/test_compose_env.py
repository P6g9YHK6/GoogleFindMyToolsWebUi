import pathlib

import pytest

from webui.settings_registry import SETTINGS

ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("name", ["docker-compose.yml", "docker-compose.dev.yml", ".env.example"])
def test_every_setting_is_listed(name):
    text = (ROOT / name).read_text()
    missing = [s.env for s in SETTINGS if f"{s.env}=" not in text]
    assert missing == [], f"{name} doesn't list {missing}"
