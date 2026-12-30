"""Shared "collapse a URL down to just scheme+host" primitive - some built-in
forwarding presets (webui/forwarders/presets.py) embed an access token
directly in the URL path, and neither the forwarding log nor a debug export
should ever surface that.
"""

import re
from urllib.parse import urlsplit

# Any scheme: Apprise's own (tgram://, discord://, ...) carry tokens too
_URL_RE = re.compile(r"\b[a-zA-Z][a-zA-Z0-9+.-]*://[^\s)'\"<>]+")


def url_origin(url: str) -> str | None:
    """scheme://host[:port] from url, dropping user:password@ and
    path/query/fragment - or None if url doesn't parse as an absolute URL at
    all. Credentials are in the URL itself for an MQTT endpoint (and for an
    HTTP one using basic auth), so they must never survive this."""
    parsed = urlsplit(url)
    if not (parsed.scheme and parsed.netloc):
        return None
    host = parsed.netloc.rpartition("@")[2]
    return f"{parsed.scheme}://{host}" if host else None


# What follows :// is a host in these. In most others (tgram://<token>/...)
# it's the secret itself.
_HOST_SCHEMES = {"http", "https", "mqtt", "mqtts", "ws", "wss"}


def redact_urls(text: str) -> str:
    """Every URL in text cut down to scheme://host, for text that ends up in
    a log or a debug export."""
    def _strip(match: re.Match) -> str:
        scheme = match.group(0).partition(":")[0].lower()
        if scheme not in _HOST_SCHEMES:
            return f"{scheme}://...(redacted)"
        try:
            origin = url_origin(match.group(0))
        except ValueError:
            origin = None
        return f"{origin}/...(redacted)" if origin else "(redacted-url)"
    return _URL_RE.sub(_strip, text or "")
