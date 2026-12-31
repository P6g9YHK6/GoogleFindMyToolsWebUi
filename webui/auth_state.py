import functools
import os
import re

from starlette.requests import Request

from Auth import token_cache
from Auth.token_cache import get_cached_value
from webui import config


def is_logged_in() -> bool:
    if config.DEMO_MODE:
        # Full public-showcase demo mode reads as a normal, already-signed-in
        # instance everywhere - see webui/demo_mode.py and webui/demo_data.py.
        # devices_placeholder_active() (webui/demo_mode.py) is the separate,
        # narrower "no account configured yet" case that must NOT go through
        # here - it deliberately keeps the real check below.
        return True
    return bool(get_cached_value("aas_token") and get_cached_value("fcm_credentials"))


def auth_store_ok() -> bool:
    """Whether auth.yaml's most recent read actually succeeded - see
    Auth.token_cache.last_load_ok(). is_logged_in() alone can't tell a
    corrupt store apart from a legitimately logged-out one."""
    if config.DEMO_MODE:
        return True
    return token_cache.last_load_ok()


def login_required(handler):
    """Route decorator: renders _not_signed_in.html instead of running
    handler when logged out. `templates` is imported inside the wrapper, not
    at module level, to avoid a cycle (webui.templating -> webui.scheduler ->
    this module)."""
    @functools.wraps(handler)
    async def wrapper(request: Request, **kwargs):
        if not is_logged_in():
            from webui.templating import NAV_TITLES, templates
            title = NAV_TITLES.get(request.url.path)
            if title and request.method == "GET":
                # A page of its own, with the menu and the account banner
                return templates.TemplateResponse(request, "_not_signed_in_page.html", {"page_title": title})
            return templates.TemplateResponse(request, "_not_signed_in.html", {})
        return await handler(request, **kwargs)
    return wrapper


def _has_path(value, *keys) -> bool:
    for key in keys:
        if not isinstance(value, dict) or not value.get(key):
            return False
        value = value[key]
    return True


def credential_summary() -> dict:
    """Which stored credentials exist and whether they have the expected
    shape, for the debug export. Presence and types only, never a value:
    enough to spot an auth.yaml put together by hand (a JSON string where a
    mapping belongs, a missing key) without leaking anything."""
    fcm = get_cached_value("fcm_credentials")
    shared_key = get_cached_value("shared_key")
    return {
        "store_loaded": token_cache.last_load_ok(),
        "username": bool(get_cached_value("username")),
        "aas_token": bool(get_cached_value("aas_token")),
        "shared_key": bool(shared_key),
        "shared_key_is_32_byte_hex": isinstance(shared_key, str) and len(shared_key) == 64
        and all(c in "0123456789abcdefABCDEF" for c in shared_key),
        "fcm_credentials": bool(fcm),
        "fcm_credentials_type": type(fcm).__name__,
        "fcm_parts": {
            "gcm.android_id": _has_path(fcm, "gcm", "android_id"),
            "gcm.security_token": _has_path(fcm, "gcm", "security_token"),
            "fcm.registration.token": _has_path(fcm, "fcm", "registration", "token"),
            "keys.private": _has_path(fcm, "keys", "private"),
            "keys.public": _has_path(fcm, "keys", "public"),
            "keys.secret": _has_path(fcm, "keys", "secret"),
        },
    }


def secret_values() -> set[str]:
    """Every account secret a file leaving this app must never contain:
    the whole auth store (Google and Apple), the store's encryption key,
    the web UI password and the Apprise URLs (which carry their own tokens).
    Never shown anywhere: only matched against (see the debug export)."""
    from webui import settings_store

    values = set(token_cache.all_secret_strings())
    settings = settings_store.load()
    extra = [os.environ.get("SECRETS_ENCRYPTION_KEY"), settings.get("http_password")]
    extra += re.split(r"[,\n]+", settings.get("apprise_urls") or "")
    values.update(v.strip() for v in extra if v and len(v.strip()) >= 8)
    return values
