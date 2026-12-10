"""App settings as the rest of the app reads them - a thin front for
webui/settings_registry.py, which holds every setting: an environment
variable wins, then config.yaml (the Config page), then the default.

Callers read through load() on every use, so "live" settings (throttle,
Apprise, semantic places, lost mode contact...) apply as soon as the Config
page saves them.
"""

import threading

from webui import settings_registry

_lock = threading.Lock()


def load() -> dict:
    with _lock:
        return settings_registry.load_all()


def save(data: dict) -> list[str]:
    """Persists data to config.yaml, env-set keys excepted. Returns the
    labels of settings that only apply after a restart and changed."""
    with _lock:
        return settings_registry.save(data)


def apprise_env() -> dict:
    """The current Apprise settings, shaped as the env-var dict
    webui.notify.configure_apprise_logging() expects."""
    settings = load()
    return {
        "APPRISE_URLS": settings["apprise_urls"],
        "APPRISE_NOTIFY_LEVEL": settings["apprise_notify_level"],
    }
