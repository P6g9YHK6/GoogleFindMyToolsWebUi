import base64
import hmac
import logging
from urllib.parse import urlsplit

from starlette.datastructures import Headers
from starlette.responses import PlainTextResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from webui import config

logger = logging.getLogger("webui.auth_middleware")

_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def _hostname(value: str) -> str:
    try:
        return (urlsplit(value if "://" in value else f"//{value}").hostname or "").lower()
    except ValueError:
        return ""


class SameOriginMiddleware:
    """Refuses changes and websockets another website asks for. A browser
    sends its saved Basic Auth login along with those too, so the password
    alone doesn't stop them. Anything that isn't a browser sends no Origin
    and isn't affected.

    Hostnames only: a proxy often passes the Host header on without its
    port. One that replaces the hostname itself needs TRUSTED_ORIGINS."""

    def __init__(self, app: ASGIApp):
        self.app = app

    @staticmethod
    def _allowed(scope: Scope) -> bool:
        if scope["type"] == "http" and scope["method"] in _SAFE_METHODS:
            return True
        headers = Headers(scope=scope)
        origin = headers.get("origin")
        if not origin or headers.get("sec-fetch-site") == "same-origin":
            return True
        known = {_hostname(h) for h in (headers.get("host", ""), headers.get("x-forwarded-host", "").split(",")[0],
                                        *(config.TRUSTED_ORIGINS or "").split(","))}
        return _hostname(origin.strip()) in known - {""}

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] not in ("http", "websocket") or self._allowed(scope):
            await self.app(scope, receive, send)
            return
        origin = _hostname(Headers(scope=scope).get("origin", "")) or "an unknown site"
        logger.warning("Refused a %s request coming from %s. If that is this web UI behind a proxy, "
                       "set TRUSTED_ORIGINS to that hostname.", scope["type"], origin)
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 4403})
            return
        await PlainTextResponse(
            f"Refused: this request comes from {origin}, not from this web UI. "
            "Behind a proxy, set TRUSTED_ORIGINS to that hostname.", status_code=403)(scope, receive, send)


class BasicAuthMiddleware:
    """Gates the whole app behind HTTP Basic Auth: HTTP_USER + HTTP_PASSWORD.

    No-op if either is unset, so the web UI stays usable without
    configuration for a trusted LAN. Plain ASGI (not BaseHTTPMiddleware) so
    it also covers WebSocket handshakes, not just regular HTTP requests.
    """

    def __init__(self, app: ASGIApp):
        self.app = app

    @staticmethod
    def _enabled() -> bool:
        return bool(config.HTTP_USER and config.HTTP_PASSWORD)

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] in ("http", "websocket") and scope.get("path") != "/health" and config.PASSWORD_UNKNOWN:
            # Fail closed: a password was set, but the file it's in broke
            if scope["type"] == "websocket":
                await send({"type": "websocket.close", "code": 4401})
                return
            await PlainTextResponse("config.yaml can't be read and has the password for this web UI in it, so it stays "
                                    "locked. Fix or restore the file, then restart.", status_code=503)(scope, receive, send)
            return

        if not self._enabled() or scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return

        if scope["type"] == "http" and scope.get("path") == "/health":
            # Docker's HEALTHCHECK (see docker/web/healthcheck.py) hits this
            # from inside the container with no credentials, and it reveals
            # nothing beyond "the process is up" - not worth making the
            # container orchestrator's liveness probe carry HTTP_USER/
            # HTTP_PASSWORD around to ask a question this trivial.
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers") or [])
        auth_header = headers.get(b"authorization", b"").decode("latin-1")

        if self._is_authorized(auth_header):
            await self.app(scope, receive, send)
            return

        if auth_header:
            # Only log when credentials were actually sent and rejected - not
            # on every plain request, since a browser's very first hit of any
            # protected page has no Authorization header at all (that's what
            # prompts it to ask the user for one), and logging that as a
            # "failed login" would just be noise on every normal visit.
            client = scope.get("client")
            client_host = client[0] if client else "unknown"
            logger.warning("Rejected %s request from %s: invalid credentials", scope["type"], client_host)

        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 4401})
            return

        await send({
            "type": "http.response.start",
            "status": 401,
            "headers": [
                (b"www-authenticate", b'Basic realm="GoogleFindMyToolsWebUi"'),
                (b"content-type", b"text/plain"),
            ],
        })
        await send({"type": "http.response.body", "body": b"Unauthorized"})

    @staticmethod
    def _is_authorized(auth_header: str) -> bool:
        if not auth_header.startswith("Basic "):
            return False
        try:
            decoded = base64.b64decode(auth_header[len("Basic "):]).decode("utf-8")
            username, _, password = decoded.partition(":")
        except Exception:
            return False

        # Compared as bytes: compare_digest refuses a str with an accent in it.
        # Only ever reached once _enabled has confirmed both are set (see
        # above) - the "or ''" fallbacks are just to satisfy compare_digest's
        # str-only signature, not a real code path (a blank fallback would
        # simply fail the comparison, not match anything).
        return (
            hmac.compare_digest(username.encode(), (config.HTTP_USER or "").encode())
            and hmac.compare_digest(password.encode(), (config.HTTP_PASSWORD or "").encode())
        )
