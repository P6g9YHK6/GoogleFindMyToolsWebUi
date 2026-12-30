"""The one forwarder every endpoint sends through, generic HTTP with
{{variable}} templating - Traccar and Nextcloud PhoneTrack are just presets
that pre-fill this (see presets.py), not separate code paths."""

import json
import logging
import re
import time
from urllib.parse import quote

import httpx

from webui import demo_mode

logger = logging.getLogger("webui.forwarders.custom")

TIMEOUT_S = 10
# Bounded so one misconfigured destination's oversized error page can't blow
# up the forwarding log file.
MAX_LOGGED_RESPONSE_CHARS = 2000
_TOKEN_RE = re.compile(r"\{\{(\w+)\}\}")


def _in_json_string(before: str) -> bool:
    """Whether the text right after `before` is inside a "..." of a JSON body."""
    return len(re.findall(r'(?<!\\)(?:\\\\)*"', before)) % 2 == 1


def _render(template: str, ctx: dict, kind: str = "text", raw_keys=()) -> str:
    """Substitutes {{name}} tokens from ctx. A token ctx has never heard of
    (e.g. a typo) is left in place rather than dropped, so a bad template is
    obvious in the request itself. A *known* variable that's simply unset for
    this reading (e.g. {{altitude_m}} on a SEMANTIC/named-location fix, which
    carries no altitude) resolves to "" instead - leaving the literal
    "{{altitude_m}}" in a sent URL/body isn't a visible typo, it's a string
    some destinations (e.g. Traccar's OsmAnd decoder) then fail to parse as a
    number. Either way a token that resolves to "" logs a warning, since
    otherwise nothing looks broken - unless it's quoted ("{{battery_pct}}"),
    where an empty string is a valid, deliberate value (e.g. the Home
    Assistant MQTT preset's fields that only phones fill in).

    kind says what the value lands in, so it can't break out of it: "url"
    percent-encodes it (a # in a nickname would cut off the rest of the
    URL), "json" escapes it, and an empty value outside quotes becomes null.
    raw_keys (an endpoint's legacy "variables") are part of the template
    itself and go in as they are."""
    if not template:
        return ""

    def repl(m: re.Match) -> str:
        key = m.group(1)
        if key not in ctx:
            return m.group(0)
        value = ctx[key]
        rendered = "" if value is None else str(value)
        if kind == "url" and key not in raw_keys and m.start() > 0:
            rendered = quote(rendered, safe="")
        elif kind == "json" and key not in raw_keys:
            if rendered == "" and not _in_json_string(template[:m.start()]):
                return "null"
            rendered = json.dumps(rendered, ensure_ascii=False)[1:-1]
        quoted = template[m.start() - 1:m.start()] == '"' and template[m.end():m.end() + 1] == '"'
        if rendered == "" and not quoted:
            logger.warning("Template variable {{%s}} resolved to an empty value", key)
        return rendered

    return _TOKEN_RE.sub(repl, template)


# device_meta fields with a dedicated {{name}} - everything else becomes
# {{label_<key>}} instead (see build_context below). Also used by
# presets.py's device_label_variables() to know which keys to skip.
NAMED_DEVICE_META_KEYS = ("manufacturer", "model", "type", "type_id", "image_url")


def _freshness(fix_time, tracker_id: str) -> str:
    """fresh/stale/unknown for this fix's age, by the same rule and threshold
    as the Devices page's freshness chip (staleness.display_status)."""
    if fix_time is None:
        return "unknown"
    # Imported here: staleness imports config_store, which imports this module.
    from webui import staleness
    from webui.forwarders import latest_values_store

    threshold_s = staleness.DEFAULT_DISPLAY_THRESHOLD_S
    if tracker_id:
        threshold_s = latest_values_store.get_device_staleness(tracker_id).get("threshold_s") or threshold_s
    return "stale" if time.time() - fix_time > threshold_s else "fresh"


def build_context(
    endpoint_cfg: dict, location: dict, device_name: str, device_alias: str | None = None,
    tracker_id: str = "", device_meta: dict | None = None,
) -> dict:
    """Every {{variable}} available to this endpoint's templates.

    device_alias falls back to device_name when not given (google_name vs
    display_name - see webui/scheduler.py for where the two get told apart).
    device_meta is what get_device_details knows about the device
    (manufacturer, model, category, photo, phone-only info); its
    NAMED_DEVICE_META_KEYS fields get their own {{name}}, everything else
    becomes {{label_<key>}}."""
    ctx = {
        "latitude": location.get("latitude"),
        "longitude": location.get("longitude"),
        "altitude_m": location.get("altitude"),
        "accuracy_m": location.get("accuracy"),
        # Common.proto's Status enum, as a string name - SEMANTIC for a
        # named-location reading, LAST_KNOWN/CROWDSOURCED/AGGREGATED for a
        # real fix. status_id is the same thing as its raw numeric value.
        "status": location.get("status") or "",
        "status_id": location.get("status_id") if location.get("status_id") is not None else "",
        "is_semantic": bool(location.get("is_semantic")),
        "semantic_name": location.get("semantic_name") or "",
        "own_report": bool(location.get("is_own_report")),
        # Phones only, from the phone's own answer (webui/deps.py's
        # with_phone_status) - blank for trackers or when it didn't answer.
        "battery_pct": location.get("battery_pct") if location.get("battery_pct") is not None else "",
        "wifi_ssid": location.get("wifi_ssid") or "",
        "sim_name": location.get("sim_name") or "",
        "google_timestamp": location.get("time"),
        "current_timestamp": int(time.time()),
        # google_timestamp's old name - not offered as a chip anymore, but
        # kept resolving so an endpoint saved before the rename still works.
        "fix_timestamp": location.get("time"),
        "device_name": device_name or "",
        "device_alias": (device_alias if device_alias is not None else device_name) or "",
        "endpoint_alias": endpoint_cfg.get("alias") or "",
        "tracker_id": tracker_id or "",
        "freshness": _freshness(location.get("time"), tracker_id),
    }
    meta = device_meta or {}
    for key in NAMED_DEVICE_META_KEYS:
        # "is not None", not "or \"\"" - type_id can legitimately be 0.
        value = meta.get(key)
        ctx[key] = value if value is not None else ""
    for key, value in meta.items():
        if key not in NAMED_DEVICE_META_KEYS:
            ctx[f"label_{key}"] = value if value is not None else ""
    # Legacy per-endpoint "variables" table, dropped from the UI but still
    # honored for anything saved before that change.
    ctx.update(endpoint_cfg.get("variables") or {})
    return ctx


def forward_to_custom(
    endpoint_cfg: dict, location: dict, device_name: str = "", device_alias: str | None = None,
    tracker_id: str = "", device_meta: dict | None = None, response_out: dict | None = None,
) -> bool:
    """response_out, if given, is filled with the destination's actual
    status_code/body (truncated) - the return value only says whether the
    request was *sent*, which can't tell apart a destination that answers
    200 while silently rejecting the point."""
    if location.get("latitude") is None:
        # A real fix with no coordinates, or a SEMANTIC reading with no
        # configured mapping - either way there's nothing to send.
        return False

    url_template = (endpoint_cfg.get("url") or "").strip()
    if not url_template:
        return False

    if demo_mode.is_demo_mode():
        return True

    ctx = build_context(endpoint_cfg, location, device_name, device_alias, tracker_id, device_meta)
    # Query params live in the URL itself (a literal "?key=value"), not a
    # separate table - passing a `params=` kwarg to httpx would replace
    # rather than merge with it, silently discarding a typed-in querystring.
    raw_keys = endpoint_cfg.get("variables") or {}
    url = _render(url_template, ctx, "url", raw_keys)
    headers = {k: _render(v, ctx) for k, v in (endpoint_cfg.get("headers") or {}).items()}
    method = (endpoint_cfg.get("method") or "GET").strip().upper() or "GET"

    body_type = endpoint_cfg.get("body_type") or "none"
    body_raw = endpoint_cfg.get("body") or ""
    content: str | None = None
    data: dict[str, str] | None = None

    if body_type == "json" and body_raw.strip():
        content = _render(body_raw, ctx, "json", raw_keys)
        headers.setdefault("Content-Type", "application/json")
    elif body_type == "raw" and body_raw.strip():
        content = _render(body_raw, ctx)
    elif body_type == "form" and body_raw.strip():
        # One "key=value" pair per line, same {{variable}} substitution.
        data = {}
        for line in body_raw.splitlines():
            if "=" in line:
                k, _, v = line.partition("=")
                data[k.strip()] = _render(v.strip(), ctx)

    # UTF-8, not httpx's default ASCII - a header templated from a tracker's
    # name (e.g. "Clés") would otherwise raise before anything gets sent.
    response = httpx.request(
        method, url, headers=httpx.Headers(headers, encoding="utf-8"), timeout=TIMEOUT_S, content=content, data=data,
    )
    if response_out is not None:
        # Captured before raise_for_status() - a non-2xx's body is exactly
        # what's worth logging, not just its status.
        body = response.text
        if len(body) > MAX_LOGGED_RESPONSE_CHARS:
            body = body[:MAX_LOGGED_RESPONSE_CHARS] + "... (truncated)"
        response_out["status_code"] = response.status_code
        response_out["body"] = body
    response.raise_for_status()
    return True


def preview_request(
    endpoint_cfg: dict, location: dict, device_name: str = "", device_alias: str | None = None,
    tracker_id: str = "", device_meta: dict | None = None,
) -> dict:
    """Non-sending dry-run of forward_to_custom, for the "Send now"
    confirmation - kept alongside it so the two can't drift on templating."""
    ctx = build_context(endpoint_cfg, location, device_name, device_alias, tracker_id, device_meta)
    raw_keys = endpoint_cfg.get("variables") or {}
    url = _render((endpoint_cfg.get("url") or "").strip(), ctx, "url", raw_keys)
    headers = {k: _render(v, ctx) for k, v in (endpoint_cfg.get("headers") or {}).items()}
    body_type = endpoint_cfg.get("body_type") or "none"
    body = (_render(endpoint_cfg.get("body") or "", ctx, "json" if body_type == "json" else "text", raw_keys)
            if body_type != "none" else "")
    return {
        "method": (endpoint_cfg.get("method") or "GET").strip().upper() or "GET",
        "url": url, "headers": headers, "body_type": body_type, "body": body,
    }


__all__ = ["forward_to_custom", "build_context", "preview_request", "TIMEOUT_S"]
