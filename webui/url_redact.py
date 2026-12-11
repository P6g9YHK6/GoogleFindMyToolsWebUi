"""Shared "collapse a URL down to just scheme+host" primitive - some built-in
forwarding presets (webui/forwarders/presets.py) embed an access token
directly in the URL path, and neither the forwarding log nor a debug export
should ever surface that.
"""

from urllib.parse import urlsplit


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
