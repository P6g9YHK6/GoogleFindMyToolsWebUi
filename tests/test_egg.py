"""The easter egg (webui/static/egg.js): seven taps on the sidebar's version
open it. These only check it stays wired in: the version is marked as its
spot, the script is loaded and built, and it never talks to the server."""

from pathlib import Path

EGG = Path(__file__).parent.parent / "webui" / "static" / "egg.js"


def test_version_is_the_eggs_spot(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "<dt data-egg>Version</dt>" in resp.text
    assert '<script src="/static/dist/egg.js" defer></script>' in resp.text


def test_egg_is_built_with_the_other_scripts():
    package = (Path(__file__).parent.parent / "package.json").read_text()
    assert "webui/static/egg.js" in package


def test_egg_changes_nothing():
    source = EGG.read_text()
    for call in ("fetch(", "XMLHttpRequest", "localStorage", "sessionStorage", "document.cookie", "htmx."):
        assert call not in source, f"the egg must not use {call}"
    assert 'setAttribute("aria-hidden", "true")' in source
    assert "prefers-reduced-motion" in source
