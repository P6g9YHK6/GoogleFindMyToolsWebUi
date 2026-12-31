"""Tests for webui/update_check.py, the footer's "Update available" chip."""

import httpx
import pytest

from webui import config, update_check

OLD_SHA = "a" * 40
NEW_SHA = "b" * 40


@pytest.fixture(autouse=True)
def reset_state(monkeypatch):
    monkeypatch.setattr(update_check, "_state", {"available": False, "url": "", "latest": ""})
    monkeypatch.setattr(update_check, "_notified", {"latest": ""})


def _build(monkeypatch, sha, branch):
    monkeypatch.setattr(config, "GFMT_BUILD_SHA", sha)
    monkeypatch.setattr(config, "GFMT_BUILD_BRANCH", branch)


def _client(handler):
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


@pytest.mark.parametrize("sha, branch, expected", [
    (OLD_SHA, "main", "dev"),
    (OLD_SHA, "v2.3.1", "release"),
    ("dev", "main", None),
    (OLD_SHA, "", None),
    (OLD_SHA, "some-branch", None),
])
def test_channel(monkeypatch, sha, branch, expected):
    _build(monkeypatch, sha, branch)
    assert update_check.channel() == expected


@pytest.mark.parametrize("latest, available", [
    ("v2.4.0", True),
    ("v2.3.1", False),
    ("v2.2.9", False),
    ("nightly", False),
])
async def test_release_channel(monkeypatch, latest, available):
    _build(monkeypatch, OLD_SHA, "v2.3.1")

    def handler(request):
        assert request.url.path.endswith("/releases/latest")
        return httpx.Response(200, json={"tag_name": latest, "html_url": f"https://example/{latest}"})

    async with _client(handler) as client:
        await update_check.check_once(client)
    assert update_check.status()["available"] is available
    assert update_check.status()["url"] == (f"https://example/{latest}" if available else "")


# A merged Dependabot PR starts its image build with workflow_dispatch
@pytest.mark.parametrize("event", ["push", "workflow_dispatch"])
@pytest.mark.parametrize("head, available", [(NEW_SHA, True), (OLD_SHA, False)])
async def test_dev_channel(monkeypatch, head, available, event):
    _build(monkeypatch, OLD_SHA, "main")

    def handler(request):
        assert request.url.path.endswith("/actions/workflows/docker-publish.yml/runs")
        assert request.url.params["status"] == "success"
        assert request.url.params["branch"] == "main"
        return httpx.Response(200, json={"workflow_runs": [
            {"head_sha": "c" * 40, "event": "schedule"}, {"head_sha": head, "event": event}]})

    async with _client(handler) as client:
        await update_check.check_once(client)
    status = update_check.status()
    assert status["available"] is available
    if available:
        assert status["url"].endswith(f"/compare/{OLD_SHA}...{NEW_SHA}")


async def test_failure_keeps_previous_state(monkeypatch):
    _build(monkeypatch, OLD_SHA, "main")
    update_check._state.update(available=True, url="https://example/x", latest="bbbbbbb")

    async with _client(lambda request: httpx.Response(403, json={"message": "rate limited"})) as client:
        await update_check.check_once(client)
    assert update_check.status()["available"] is True


async def test_local_build_never_asks(monkeypatch):
    _build(monkeypatch, "dev", "")

    def handler(request):
        raise AssertionError("no request expected")

    async with _client(handler) as client:
        await update_check.check_once(client)
    assert update_check.status()["available"] is False


async def test_loop_returns_when_turned_off(monkeypatch):
    _build(monkeypatch, OLD_SHA, "main")
    monkeypatch.setattr(config, "UPDATE_CHECK", False)
    await update_check.check_loop()


def test_footer_shows_the_chip_only_when_available(client):
    assert 'class="update-chip"' not in client.get("/logs").text
    update_check._state.update(available=True, url="https://example/compare", latest="bbbbbbb")
    html = client.get("/logs").text
    assert 'class="update-chip" href="https://example/compare"' in html
    assert "Update available" in html


def _release_handler(latest):
    return lambda request: httpx.Response(200, json={"tag_name": latest, "html_url": f"https://example/{latest}"})


async def test_a_new_version_is_logged_once_as_a_warning(monkeypatch, caplog):
    """A WARNING is what webui/notify.py forwards to Apprise."""
    _build(monkeypatch, OLD_SHA, "v2.3.1")

    with caplog.at_level("WARNING", logger="webui.update_check"):
        for _ in range(3):
            async with _client(_release_handler("v2.4.0")) as client:
                await update_check.check_once(client)
        async with _client(_release_handler("v2.5.0")) as client:
            await update_check.check_once(client)

    messages = [r.getMessage() for r in caplog.records if r.levelname == "WARNING"]
    assert messages == ["Update available: v2.4.0. Changes: https://example/v2.4.0",
                        "Update available: v2.5.0. Changes: https://example/v2.5.0"]


async def test_no_update_logs_nothing(monkeypatch, caplog):
    _build(monkeypatch, OLD_SHA, "v2.3.1")

    with caplog.at_level("WARNING", logger="webui.update_check"):
        async with _client(_release_handler("v2.3.1")) as client:
            await update_check.check_once(client)

    assert not [r for r in caplog.records if r.levelname == "WARNING"]


async def test_dev_update_names_the_image(monkeypatch, caplog):
    _build(monkeypatch, OLD_SHA, "main")

    def handler(request):
        return httpx.Response(200, json={"workflow_runs": [{"head_sha": NEW_SHA, "event": "push"}]})

    with caplog.at_level("WARNING", logger="webui.update_check"):
        async with _client(handler) as client:
            await update_check.check_once(client)

    assert f"Update available: a new :dev image ({NEW_SHA[:7]})" in caplog.text
