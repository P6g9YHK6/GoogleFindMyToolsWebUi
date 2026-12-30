from itertools import zip_longest

import yaml
from fastapi import APIRouter, Form, HTTPException, Request

from Auth.fcm_receiver import FcmReceiver
from Auth.token_cache import clear_all_cached_values, get_cached_value
from SpotApi.identity_key import clear_identity_key_cache
from webui import browser_provisioning, demo_data, demo_mode, notify, settings_registry, settings_store
from webui.auth_state import is_logged_in
from webui.deps import query_gate
from webui.templating import templates

_SEMANTIC_MATCH_MODES = ("full", "partial")


def _to_semantic_accuracy(value) -> float:
    """A mapping's optional accuracy, in meters - blank/missing is 0, the same
    value a named-location reading already decodes with. Raises on anything
    that isn't a finite, non-negative number."""
    accuracy = float(value or 0)
    if not 0 <= accuracy < float("inf"):
        raise ValueError("accuracy must be a non-negative number")
    return accuracy


def _to_semantic_map(value) -> dict:
    """Used as an _APP_SETTINGS_SCHEMA caster for the YAML-edit path - see
    _parse_semantic_map_form for the structured-form equivalent. Expects
    {name: {"latitude": ..., "longitude": ..., "altitude": ...,
    "accuracy": ..., "match_mode": "full"|"partial"}}; raises (caught by
    _validate_app_settings, same as every other caster here) on anything
    else, including a name with no coordinates/altitude, a non-numeric one,
    a negative accuracy, or an unrecognized match_mode. accuracy defaults to
    0, match_mode to "full"."""
    if not isinstance(value, dict):
        raise TypeError("not a mapping")
    result = {}
    for name, coords in value.items():
        if not isinstance(name, str) or not name.strip():
            raise ValueError("semantic name must be a non-empty string")
        if not isinstance(coords, dict):
            raise TypeError("coordinates must be a mapping")
        match_mode = coords.get("match_mode", "full")
        if match_mode not in _SEMANTIC_MATCH_MODES:
            raise ValueError(f"match_mode must be one of {_SEMANTIC_MATCH_MODES}")
        if "latitude" not in coords or "longitude" not in coords or "altitude" not in coords:
            raise ValueError("latitude, longitude and altitude are all required")
        result[name] = {
            "latitude": float(coords["latitude"]),
            "longitude": float(coords["longitude"]),
            "altitude": float(coords["altitude"]),
            "accuracy": _to_semantic_accuracy(coords.get("accuracy")),
            "match_mode": match_mode,
        }
    return result


def _parse_semantic_map_form(form) -> dict:
    """Structured-form equivalent of _to_semantic_map above - reads the
    semantic_name[]/semantic_lat[]/semantic_lon[]/semantic_alt[]/
    semantic_accuracy[]/semantic_match_mode[] rows posted by the "Semantic location
    mapping" table (see auth/_app_settings.html), same parallel-list
    convention as webui/forwarders/settings_service.py's parse_kv_rows for
    endpoint headers. A row with a blank name or a non-numeric lat/lon is
    silently dropped rather than rejecting the whole save - the same "just
    skip a genuinely empty row" leniency an unchecked checkbox or blank text
    field gets elsewhere on this form. An unrecognized/missing match_mode
    falls back to "full" instead of dropping the row - coordinates are what
    make a row valid, not the match type. A blank/non-numeric altitude drops
    the row too, same as a blank/non-numeric latitude or longitude. A blank
    or invalid accuracy falls back to 0 instead, same reasoning as match_mode."""
    names = form.getlist("semantic_name")
    lats = form.getlist("semantic_lat")
    lons = form.getlist("semantic_lon")
    alts = form.getlist("semantic_alt")
    accuracies = form.getlist("semantic_accuracy")
    match_modes = form.getlist("semantic_match_mode")
    result = {}
    for name, lat, lon, alt, accuracy, match_mode in zip_longest(names, lats, lons, alts, accuracies, match_modes, fillvalue=""):
        name = name.strip()
        if not name:
            continue
        try:
            accuracy = _to_semantic_accuracy(accuracy)
        except ValueError:
            accuracy = 0.0
        try:
            entry = {
                "latitude": float(lat),
                "longitude": float(lon),
                "altitude": float(alt),
                "accuracy": accuracy,
                "match_mode": match_mode if match_mode in _SEMANTIC_MATCH_MODES else "full",
            }
        except (TypeError, ValueError):
            continue
        result[name] = entry
    return result


router = APIRouter()

# Every credential the sign-in flow can produce - shown as a per-key present/
# missing breakdown on the Config page instead of just one pass/fail bit, so
# a partial failure (e.g. aas_token cached but fcm_credentials never got
# written) is visible at a glance instead of needing to shell in and read
# secrets.json by hand to find out, as happened repeatedly while chasing that
# exact bug.
_DIAGNOSTIC_KEYS = ["username", "aas_token", "fcm_credentials", "shared_key", "owner_key"]


def _auth_status() -> dict:
    if demo_mode.is_demo_mode():
        # A fully "signed in" account, not the real (empty-in-demo-mode)
        # token cache - see webui/demo_data.py.
        return demo_data.demo_auth_status()
    return {
        "logged_in": is_logged_in(),
        "username": get_cached_value("username"),
        # The account sign-in and the E2EE shared-key confirmation are two
        # separate steps (see webui/browser_provisioning.py) - surface both,
        # since being "logged in" alone doesn't mean locate will work yet.
        "shared_key_ready": get_cached_value("shared_key") is not None,
        "diagnostics": [
            {"name": name, "present": get_cached_value(name) is not None}
            for name in _DIAGNOSTIC_KEYS
        ],
        # Set if the browser/X11 processes from the last sign-in attempt
        # didn't all exit cleanly on their own - see _teardown() in
        # webui/browser_provisioning.py.
        "cleanup_warning": browser_provisioning.get_state().get("cleanup_warning"),
    }


@router.get("/auth")
async def auth_page(request: Request):
    return templates.TemplateResponse(request, "auth/login.html", {
        "status": _auth_status(), **_settings_context(),
    })


# Shown on that account's card instead of under App settings.
ACCOUNT_SECTIONS = {
    "google": ("Google API limits", "Sign-in browser"),
    "apple": ("Apple",),
}
_ACCOUNT_KEYS = {account: {s.key for s in settings_registry.SETTINGS if s.section in sections}
                 for account, sections in ACCOUNT_SECTIONS.items()}
_APP_KEYS = set(settings_registry.BY_KEY).difference(*_ACCOUNT_KEYS.values())


def _by_section(rows: list[dict], names) -> list[tuple]:
    return [(name, [r for r in rows if r["setting"].section == name]) for name in names]


def _account_settings(account: str, rows: list[dict], **outcome) -> dict:
    """What auth/_account_settings.html renders."""
    return {"name": account, "sections": _by_section(rows, ACCOUNT_SECTIONS[account]), **outcome}


def _settings_context(saved: bool = False, restart_needed: list[str] | None = None,
                      error: str | None = None) -> dict:
    """What auth/_app_settings.html and the account cards render: every
    setting by section, with its value and where it comes from
    (settings_registry.describe)."""
    rows = settings_registry.describe()
    on_cards = {name for sections in ACCOUNT_SECTIONS.values() for name in sections}
    return {
        "settings_sections": _by_section(rows, [n for n in settings_registry.SECTIONS if n not in on_cards]),
        "account_settings": [_account_settings(account, rows) for account in ACCOUNT_SECTIONS], "app_settings": settings_store.load(),
        "secret_mask": settings_registry.SECRET_MASK,
        "saved": saved, "restart_needed": restart_needed or [], "settings_error": error,
    }


def _values_from_form(form, keys: set[str]) -> tuple[dict, list[str]]:
    """One posted Config page form as typed values: only the given keys, the
    ones that form shows, since a box missing from it would read as
    unticked. Env-set settings are left out (their fields are disabled
    anyway). An empty secret field keeps the
    stored secret unless its Clear box is ticked."""
    values: dict = {}
    errors = []
    for setting in settings_registry.SETTINGS:
        key = setting.key
        if key not in keys or settings_registry.env_locked(key):
            continue
        if key == "semantic_location_map":
            values[key] = _parse_semantic_map_form(form)
            continue
        if setting.type == "bool":
            values[key] = form.get(key) == "1"
            continue
        raw = form.get(key)
        if raw is None:
            continue
        if setting.secret and str(raw) == "":
            if form.get(f"clear_{key}") == "1":
                values[key] = ""
            continue
        try:
            values[key] = settings_registry.parse(setting, raw)
        except ValueError as e:
            errors.append(str(e))
    return values, errors


def _apply_app_settings(values: dict) -> list[str]:
    restart_needed = settings_store.save(values)
    # Apprise and the query throttle read their settings on every use, so a
    # save takes effect right away - no restart needed for either.
    notify.configure_apprise_logging(env=settings_store.apprise_env())
    return restart_needed


@router.post("/auth/settings")
async def save_app_settings(request: Request):
    form = await request.form()
    values, errors = _values_from_form(form, _APP_KEYS)
    if errors:
        return templates.TemplateResponse(request, "auth/_app_settings.html",
                                          _settings_context(error="; ".join(errors)))
    restart_needed = _apply_app_settings(values)
    return templates.TemplateResponse(request, "auth/_app_settings.html",
                                      _settings_context(saved=True, restart_needed=restart_needed))


@router.post("/auth/settings/account/{account}")
async def save_account_settings(request: Request, account: str):
    """The settings on one account's card."""
    if account not in ACCOUNT_SECTIONS:
        raise HTTPException(status_code=404, detail="No such account")
    values, errors = _values_from_form(await request.form(), _ACCOUNT_KEYS[account])
    outcome = ({"error": "; ".join(errors)} if errors
               else {"saved": True, "restart_needed": _apply_app_settings(values)})
    return templates.TemplateResponse(request, "auth/_account_settings.html", {
        "account": _account_settings(account, settings_registry.describe(), **outcome)})


def _yaml_text() -> str:
    """Every setting not set by an env var, secrets masked; env-set ones are
    listed in a comment header since editing them here would do nothing."""
    current = settings_store.load()
    editable, locked = {}, []
    for setting in settings_registry.SETTINGS:
        value = current[setting.key]
        if setting.secret and value:
            value = settings_registry.SECRET_MASK
        if settings_registry.env_locked(setting.key):
            locked.append(f"#   {setting.key}: set by {setting.env}")
        else:
            editable[setting.key] = value
    header = ["# Settings set by an environment variable (those always win, so they're not editable here):",
              *locked, ""] if locked else []
    return "\n".join(header) + yaml.safe_dump(editable, sort_keys=False, allow_unicode=True)


def _values_from_yaml(parsed) -> dict:
    """A YAML edit as typed values. A key left out goes back to its default;
    a masked secret keeps the stored one; an unknown key is an error."""
    if not isinstance(parsed, dict):
        raise ValueError("must be a mapping, not a list or a bare value")
    unknown = [k for k in parsed if k not in settings_registry.BY_KEY]
    if unknown:
        raise ValueError(f"unknown setting {unknown[0]!r}")
    values = {}
    for setting in settings_registry.SETTINGS:
        key = setting.key
        if settings_registry.env_locked(key):
            continue
        if key not in parsed:
            values[key] = setting.default
            continue
        raw = parsed[key]
        if setting.secret and raw == settings_registry.SECRET_MASK:
            continue
        values[key] = _to_semantic_map(raw) if key == "semantic_location_map" else settings_registry.parse(setting, raw)
    return values


@router.get("/auth/settings")
async def app_settings_form_route(request: Request):
    """Re-renders just the structured form - the "Edit as form" button's
    target when switching back out of the YAML view below."""
    return templates.TemplateResponse(request, "auth/_app_settings.html", _settings_context())


@router.get("/auth/settings/yaml")
async def app_settings_yaml_route(request: Request):
    return templates.TemplateResponse(request, "auth/_app_settings_yaml.html", {"yaml_text": _yaml_text()})


@router.post("/auth/settings/yaml")
async def save_app_settings_yaml_route(request: Request, yaml_text: str = Form(...)):
    try:
        values = _values_from_yaml(yaml.safe_load(yaml_text))
    except (yaml.YAMLError, ValueError, TypeError) as e:
        return templates.TemplateResponse(request, "auth/_app_settings_yaml.html", {
            "yaml_text": yaml_text,
            "error": f"Invalid YAML: {e}",
        })
    restart_needed = _apply_app_settings(values)
    return templates.TemplateResponse(request, "auth/_app_settings.html",
                                      {**_settings_context(saved=True, restart_needed=restart_needed),
                                       "refresh_accounts": True})


@router.get("/auth/queue")
async def auth_queue_status(request: Request):
    # Polled independently of /auth/status (see auth/login.html) - the queue
    # depth changes far more often than sign-in status, and shouldn't compete
    # with the sign-in flow's own hx-swaps into #login-status.
    return templates.TemplateResponse(request, "auth/_queue_status.html", {
        "waiting": query_gate.waiting,
    })


@router.get("/auth/banner")
async def account_banner(request: Request):
    return templates.TemplateResponse(request, "auth/_account_banner.html", {})


@router.get("/auth/status")
async def auth_status(request: Request):
    # Returns the same HTML fragment used on /auth (not raw JSON) - its only
    # caller is the "Refresh status" button's hx-get/hx-swap into #login-status.
    return templates.TemplateResponse(request, "auth/_status.html", {
        "status": _auth_status(),
    })


@router.post("/auth/clear")
async def auth_clear(request: Request):
    if demo_mode.is_demo_mode():
        # Nothing real to clear - see _auth_status() above - and this skips
        # touching the real (harmless but pointless) token cache/FcmReceiver
        # singleton on a public instance.
        return templates.TemplateResponse(request, "auth/_status.html", {"status": _auth_status()})

    if browser_provisioning.is_active():
        # Clearing mid-flow is exactly how the "aas_token present but
        # fcm_credentials missing" split-brain state kept happening: a sign-in
        # already past its own FCM registration step gets its cache wiped out
        # from under it, then goes on to write a fresh aas_token into the now-
        # empty file with nothing left to re-populate fcm_credentials. Refuse
        # instead, matching the same guard start() already uses.
        return templates.TemplateResponse(request, "auth/_status.html", {
            "status": _auth_status(),
            "clear_error": "A sign-in is currently in progress - let it finish, time out, "
                            "or fail before clearing credentials.",
        })

    clear_all_cached_values()
    # FcmReceiver is an in-process singleton that reads fcm_credentials from
    # the cache once, at first use, and never again - clearing the file alone
    # would leave it silently serving its old in-memory copy forever, so the
    # very next sign-in would look successful but never actually re-register
    # (exactly the bug chased earlier: aas_token comes back fine, fcm_credentials
    # never does, with no error either time). Reset it too so a fresh sign-in
    # right after this button actually starts clean.
    FcmReceiver().clear()
    # Decrypted tracker keys belong to the account that was just cleared.
    clear_identity_key_cache()
    return templates.TemplateResponse(request, "auth/_status.html", {
        "status": _auth_status(),
    }, headers={"HX-Trigger": "account-changed"})


_DEMO_LOGIN_DISABLED_STATE = {
    "phase": "error", "message": "Sign-in is disabled on this demo instance.", "percent": 0,
    "error": "disabled in demo mode", "cleanup_warning": None,
}


@router.post("/auth/login/start")
async def auth_login_start():
    if demo_mode.is_demo_mode():
        # Server-side block, not just the disabled button in auth/login.html
        # - never reaches browser_provisioning.start() (itself also guarded,
        # see that module) so a public instance can never be made to spin up
        # a real embedded-browser OAuth session.
        return {"started": False, "state": _DEMO_LOGIN_DISABLED_STATE}
    return await browser_provisioning.start()


@router.get("/auth/login/poll")
async def auth_login_poll():
    if demo_mode.is_demo_mode():
        return _DEMO_LOGIN_DISABLED_STATE
    return browser_provisioning.get_state()
