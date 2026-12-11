"""Apple Find My, next to Google's network: an Apple account to fetch
reports with (FindMy.py, https://github.com/malmeloo/FindMy.py), and the
private keys of the tags that advertise on Apple's network - a DIY tag
built for both networks, or any OpenHaystack-style tag.

The account state (session tokens, and the Apple ID and password FindMy.py
needs to refresh them) and every private key live in the token cache
(Auth/token_cache.py, secrets.json, encrypted at rest when that's turned
on), never in devices.yaml. Anisette data - the device attestation Apple's
login wants - comes from FindMy.py's built-in emulator unless App settings
names an anisette server; its libraries are downloaded once into the data
dir.

A tag's Apple key is attached to a device id: the Google canonic id of a
tag that's on both networks, or an "apple-..." id for one that's only on
Apple's (see extra_device_details)."""

import asyncio
import hashlib
import json
import logging
import time

from Auth.token_cache import delete_cached_value, get_cached_value, get_cached_values_with_prefix, set_cached_value
from NovaApi.ExecuteAction.LocateTracker.decrypt_locations import create_map_links
from webui import config, settings_store

logger = logging.getLogger(__name__)

APPLE_ID_PREFIX = "apple-"
_ACCOUNT_KEY = "apple_account"
_KEY_PREFIX = "apple_key_"

_lock = asyncio.Lock()
_account = None          # signed in AsyncAppleAccount, reused across fetches
_pending = None          # account waiting for its 2FA code
_pending_methods: list = []


def _anisette_provider():
    from findmy.reports.anisette import LocalAnisetteProvider, RemoteAnisetteProvider

    url = (settings_store.load().get("apple_anisette_url") or "").strip()
    if url:
        return RemoteAnisetteProvider(url)
    return LocalAnisetteProvider(libs_path=config.DATA_DIR / "anisette_libs.bin")


def _save(account) -> None:
    set_cached_value(_ACCOUNT_KEY, json.dumps(account.to_json()))


async def _load():
    global _account
    if _account is not None:
        return _account
    raw = get_cached_value(_ACCOUNT_KEY)
    if not raw:
        return None
    from findmy import AsyncAppleAccount
    from findmy.reports.state import LoginState

    account = AsyncAppleAccount.from_json(json.loads(raw), anisette_libs_path=config.DATA_DIR / "anisette_libs.bin")
    if account.login_state != LoginState.LOGGED_IN:
        await account.close()
        return None
    _account = account
    return account


def _describe_method(method) -> str:
    phone = getattr(method, "phone_number", None)
    return f"Text message to {phone}" if phone else "Code on a trusted Apple device"


async def status() -> dict:
    async with _lock:
        if _pending is not None:
            return {"state": "needs_2fa", "methods": [_describe_method(m) for m in _pending_methods]}
        account = await _load()
        if account is None:
            return {"state": "signed_out"}
        return {"state": "signed_in", "account": account.account_name}


async def sign_in(apple_id: str, password: str) -> dict:
    """Step 1. Ends signed in, or waiting for a 2FA code."""
    global _pending, _pending_methods
    from findmy import AsyncAppleAccount
    from findmy.reports.state import LoginState

    async with _lock:
        if _pending is not None:
            await _pending.close()
            _pending = None
        account = AsyncAppleAccount(_anisette_provider())
        state = await account.login(apple_id, password)
        if state == LoginState.REQUIRE_2FA:
            _pending = account
            _pending_methods = list(await account.get_2fa_methods())
        elif state == LoginState.LOGGED_IN:
            await _finish(account)
        else:
            await account.close()
            raise ValueError(f"Apple sign-in ended in state {state.name}")
    return await status()


async def request_code(method_index: int) -> None:
    """Step 2: has Apple send the code (to a trusted device or by SMS)."""
    async with _lock:
        if _pending is None or not 0 <= method_index < len(_pending_methods):
            raise ValueError("No sign-in waiting for a code - start again")
        await _pending_methods[method_index].request()


async def submit_code(method_index: int, code: str) -> dict:
    """Step 3."""
    global _pending
    from findmy.reports.state import LoginState

    async with _lock:
        if _pending is None or not 0 <= method_index < len(_pending_methods):
            raise ValueError("No sign-in waiting for a code - start again")
        state = await _pending_methods[method_index].submit(code.strip())
        if state != LoginState.LOGGED_IN:
            raise ValueError("Apple didn't accept that code")
        account, _pending = _pending, None
        await _finish(account)
    return await status()


async def _finish(account) -> None:
    global _account
    if _account is not None and _account is not account:
        await _account.close()
    _account = account
    _save(account)
    logger.info("Signed in to Apple Find My as %s", account.account_name)


async def sign_out() -> None:
    global _account, _pending
    async with _lock:
        for account in (_account, _pending):
            if account is not None:
                await account.close()
        _account = _pending = None
        delete_cached_value(_ACCOUNT_KEY)


# --- Tag keys ---------------------------------------------------------------

def get_key(device_id: str) -> dict | None:
    raw = get_cached_value(_KEY_PREFIX + device_id)
    return json.loads(raw) if raw else None


def set_key(device_id: str, private_key_b64: str, name: str = "") -> None:
    from findmy import KeyPair

    key = KeyPair.from_b64(private_key_b64.strip())  # raises on anything that isn't one
    set_cached_value(_KEY_PREFIX + device_id, json.dumps({
        "private_key_b64": key.private_key_b64,
        "hashed_adv_key_b64": key.hashed_adv_key_b64,
        "name": name.strip(),
        "added_at": int(time.time()),
    }))


def remove_key(device_id: str) -> None:
    delete_cached_value(_KEY_PREFIX + device_id)


def new_key_pair() -> tuple[str, bytes]:
    """A fresh key for a DIY tag: (private key b64, 28-byte advertisement key)."""
    from findmy import KeyPair

    key = KeyPair.new()
    return key.private_key_b64, key.adv_key_bytes


def add_apple_only_tag(name: str, private_key_b64: str) -> str:
    from findmy import KeyPair

    key = KeyPair.from_b64(private_key_b64.strip())
    device_id = APPLE_ID_PREFIX + hashlib.sha256(key.adv_key_bytes).hexdigest()[:20]
    set_key(device_id, private_key_b64, name or "Apple tag")
    return device_id


def all_keys() -> dict[str, dict]:
    keys = {}
    for cache_key, raw in get_cached_values_with_prefix(_KEY_PREFIX).items():
        if raw:
            keys[cache_key[len(_KEY_PREFIX):]] = json.loads(raw)
    return keys


def extra_device_details() -> list[dict]:
    """Apple-only tags, shaped like ProtoDecoders.decoder.get_device_details
    entries so every page lists them next to the Google devices."""
    details = []
    for device_id, key in all_keys().items():
        if not device_id.startswith(APPLE_ID_PREFIX):
            continue
        details.append({
            "name": key.get("name") or "Apple tag", "canonic_id": device_id, "last_seen": None,
            "is_phone": False, "image_url": None, "device_type": None, "type_id": None,
            "manufacturer": None, "model": None, "carrier": None, "codename": None, "imei": None,
            "registered_at": key.get("added_at"), "access": [], "android_id": None,
            "lost_mode": False, "key_rotation_needed": False, "is_shared": False, "networks": ["apple"],
        })
    return details


# --- Reports ----------------------------------------------------------------

def _to_location(report) -> dict:
    return {
        "latitude": report.latitude, "longitude": report.longitude, "altitude": None,
        "time": int(report.timestamp.timestamp()), "is_semantic": False, "semantic_name": None,
        "status": "APPLE", "status_id": None, "accuracy": report.horizontal_accuracy,
        "is_own_report": False, "map_links": create_map_links(report.latitude, report.longitude),
        "source": "apple",
    }


async def fetch_location(device_id: str) -> dict | None:
    """The newest Apple report for this device's key, or None (no key, not
    signed in, or no report in Apple's last week)."""
    key = get_key(device_id)
    if not key:
        return None
    from findmy import KeyPair

    async with _lock:
        account = await _load()
        if account is None:
            return None
        report = await account.fetch_location(KeyPair.from_b64(key["private_key_b64"]))
        # Session tokens can be refreshed along the way.
        _save(account)
    return _to_location(report) if report is not None else None


# --- Keys made at registration (Firmware page) -------------------------------
# A DIY tag registered for both networks gets its Apple key right away, but
# its Google canonic id only shows up in the device list later, with nothing
# tying it back to the registration - so the key waits here, by EID, until
# it's linked from the tracker's Manage section.
_PENDING_PREFIX = "apple_pending_"


def create_pending_for_registration(eid_hex: str, name: str) -> str:
    """Returns the public advertisement key (hex) the firmware build needs."""
    from findmy import KeyPair

    key = KeyPair.new()
    set_cached_value(_PENDING_PREFIX + eid_hex.lower(), json.dumps({
        "private_key_b64": key.private_key_b64, "name": name.strip(), "added_at": int(time.time()),
    }))
    return key.adv_key_bytes.hex()


def pending_keys() -> list[dict]:
    pending = []
    for cache_key, raw in get_cached_values_with_prefix(_PENDING_PREFIX).items():
        if raw:
            entry = json.loads(raw)
            pending.append({"eid_hex": cache_key[len(_PENDING_PREFIX):], "name": entry.get("name") or "",
                            "added_at": entry.get("added_at")})
    return sorted(pending, key=lambda p: p.get("added_at") or 0, reverse=True)


def link_pending(eid_hex: str, device_id: str) -> None:
    raw = get_cached_value(_PENDING_PREFIX + eid_hex.lower())
    if not raw:
        raise ValueError("That registration has no Apple key waiting")
    entry = json.loads(raw)
    set_key(device_id, entry["private_key_b64"], entry.get("name") or "")
    delete_cached_value(_PENDING_PREFIX + eid_hex.lower())
