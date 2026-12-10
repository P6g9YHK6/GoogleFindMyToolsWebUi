"""Lost mode: turning it on/off at Google, the contact info a finder sees
(a global default in App settings, optionally overridden per device), and a
WARNING - so it goes out through Apprise - whenever a scheduled poll brings
in a new fix for a device that's in lost mode."""

import logging

from webui import device_store, settings_store

logger = logging.getLogger(__name__)

CONTACT_FIELDS = ("phone_number", "message", "email")


def default_contact() -> dict:
    stored = settings_store.load().get("lost_contact") or {}
    return {k: str(stored.get(k) or "") for k in CONTACT_FIELDS}


def device_contact_override(canonic_id: str) -> dict | None:
    entry = device_store.load().get("devices", {}).get(canonic_id) or {}
    return entry.get("lost_contact")


def effective_contact(canonic_id: str) -> dict:
    """Per field, the device's own value if it set one, else the default."""
    contact = default_contact()
    for key, value in (device_contact_override(canonic_id) or {}).items():
        if key in CONTACT_FIELDS and value:
            contact[key] = value
    return contact


def set_device_contact_override(canonic_id: str, contact: dict) -> None:
    cleaned = {k: str(contact.get(k) or "").strip() for k in CONTACT_FIELDS}

    def _mutate(entry: dict) -> None:
        if any(cleaned.values()):
            entry["lost_contact"] = cleaned
        else:
            entry.pop("lost_contact", None)

    device_store.mutate_device(canonic_id, _mutate)


def alert_if_found(name: str, is_lost: bool, new_locations: list[dict]) -> None:
    """Called with the fixes a poll brought in that weren't seen before."""
    if not is_lost:
        return
    fixes = [loc for loc in new_locations if loc.get("latitude") is not None]
    if not fixes:
        return
    newest = max(fixes, key=lambda loc: loc.get("time") or 0)
    logger.warning(
        "Lost device %s has a new location: %.5f, %.5f (%s)",
        name, newest["latitude"], newest["longitude"],
        "own report" if newest.get("is_own_report") else (newest.get("status") or "report").lower(),
    )
