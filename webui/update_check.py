"""The footer's "Update available" chip (see base.html): asks GitHub whether a
newer image exists for the channel this one was built from.

The channel comes from .build_info's branch (see config.py's
_read_build_info): docker-publish.yml builds :dev from main, so "main" means
the dev channel, and a vX.Y.Z tag means the release channel. A local build
has neither and is never checked.

Dev compares against the last successful docker-publish run on main rather
than main's HEAD, so the chip never shows up before a :dev image with that
commit actually exists. Release compares against GitHub's latest release.

Every 6 h, unauthenticated: well under GitHub's 60 requests/hour per IP.
Any failure keeps whatever was known before, it's only a hint.

A newly found version is also logged once as a WARNING, which is what the
notification framework forwards (webui/notify.py, APPRISE_URLS), so an
update shows up there too, not only in the footer. Once per version per
start, not on every check."""

import asyncio
import logging
import re

import httpx

from webui import config

logger = logging.getLogger(__name__)

REPO = "P6g9YHK6/GoogleFindMyToolsWebUi"
_API = f"https://api.github.com/repos/{REPO}"
_INTERVAL_S = 6 * 3600
_VERSION_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")

_state: dict = {"available": False, "url": "", "latest": ""}
# The version the last notification was about, so each one is sent once.
_notified: dict = {"latest": ""}


def _version(tag: str) -> tuple[int, int, int] | None:
    m = _VERSION_RE.match(tag or "")
    return (int(m[1]), int(m[2]), int(m[3])) if m else None


def channel() -> str | None:
    if config.GFMT_BUILD_SHA == "dev":
        return None
    if config.GFMT_BUILD_BRANCH == "main":
        return "dev"
    if _version(config.GFMT_BUILD_BRANCH):
        return "release"
    return None


def status() -> dict:
    return _state


def _notify_if_new(ch: str) -> None:
    if not _state["available"] or _state["latest"] == _notified["latest"]:
        return
    _notified["latest"] = _state["latest"]
    what = f"{_state['latest']}" if ch == "release" else f"a new :dev image ({_state['latest']})"
    logger.warning("Update available: %s. Changes: %s", what, _state["url"])


async def _fetch(client: httpx.AsyncClient, path: str, **params) -> dict:
    resp = await client.get(f"{_API}{path}", params=params, headers={"Accept": "application/vnd.github+json"})
    resp.raise_for_status()
    return resp.json()


async def check_once(client: httpx.AsyncClient | None = None) -> None:
    ch = channel()
    if ch is None:
        return
    own_client = client is None
    client = client or httpx.AsyncClient(timeout=10)
    try:
        if ch == "release":
            data = await _fetch(client, "/releases/latest")
            latest = data.get("tag_name", "")
            current, newest = _version(config.GFMT_BUILD_BRANCH), _version(latest)
            available = bool(current and newest and newest > current)
            _state.update(available=available, url=data.get("html_url", "") if available else "", latest=latest)
        else:
            data = await _fetch(client, "/actions/workflows/docker-publish.yml/runs",
                                branch="main", status="success", per_page=20)
            # Not every image comes from a push: a merged Dependabot PR starts
            # its build by hand (dependabot-automerge.yml).
            runs = [r for r in data.get("workflow_runs") or [] if r.get("event") in ("push", "workflow_dispatch")]
            if not runs:
                return
            head = runs[0].get("head_sha", "")
            available = bool(head) and head != config.GFMT_BUILD_SHA
            url = f"https://github.com/{REPO}/compare/{config.GFMT_BUILD_SHA}...{head}" if available else ""
            _state.update(available=available, url=url, latest=head[:7])
        _notify_if_new(ch)
    except (httpx.HTTPError, ValueError) as e:
        logger.debug("Update check failed: %s", e)
    finally:
        if own_client:
            await client.aclose()


async def check_loop() -> None:
    if not config.UPDATE_CHECK or channel() is None:
        return
    while True:
        await check_once()
        await asyncio.sleep(_INTERVAL_S)
