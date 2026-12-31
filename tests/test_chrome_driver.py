"""Unit tests for chrome_driver.py's version-mismatch hint - detecting the
"session not created: This version of ChromeDriver only supports Chrome
version N" failure undetected_chromedriver's auto-fetched driver can hit
against a host's actual installed Chrome, and surfacing an actionable hint
instead of leaving the raw Selenium message to speak for itself."""

import logging

import pytest

import chrome_driver


@pytest.mark.parametrize("message", [
    "session not created: This version of ChromeDriver only supports Chrome version 150",
    "Message: session not created: probe failed with unhandled error",
])
def test_version_mismatch_hint_detects_known_signatures(message):
    hint = chrome_driver._version_mismatch_hint(Exception(message))
    assert "GFMT_CHROME_BINARY" in hint
    assert "Docker" in hint


def test_version_mismatch_hint_ignores_unrelated_failures():
    assert chrome_driver._version_mismatch_hint(Exception("Chrome not found")) == ""


def test_create_driver_raises_with_the_hint_on_a_version_mismatch(monkeypatch, caplog):
    def raise_version_mismatch(*a, **kw):
        raise Exception(
            "session not created: This version of ChromeDriver only supports "
            "Chrome version 150; Current browser version is 149.0.7827.156"
        )

    monkeypatch.setattr(chrome_driver, "find_chrome", lambda: None)
    monkeypatch.setattr(chrome_driver.uc, "Chrome", raise_version_mismatch)

    with caplog.at_level(logging.WARNING, logger="chrome_driver"):
        with pytest.raises(Exception, match="GFMT_CHROME_BINARY"):
            chrome_driver.create_driver()

    # both the default and the headless-fallback attempt logged the hint
    assert sum("GFMT_CHROME_BINARY" in r.message for r in caplog.records) >= 2


def test_create_driver_does_not_add_the_hint_for_unrelated_failures(monkeypatch, caplog):
    def raise_plain(*a, **kw):
        raise Exception("Message: unknown error: cannot find Chrome binary")

    monkeypatch.setattr(chrome_driver, "find_chrome", lambda: None)
    monkeypatch.setattr(chrome_driver.uc, "Chrome", raise_plain)

    with caplog.at_level(logging.WARNING, logger="chrome_driver"):
        with pytest.raises(Exception):
            chrome_driver.create_driver()

    assert "version mismatch" not in caplog.text


def test_create_driver_quits_only_the_driver_it_created_last(monkeypatch):
    class FakeDriver:
        def __init__(self, *a, **kw):
            self.quit_calls = 0

        def quit(self):
            self.quit_calls += 1

    def no_shell(*a, **kw):
        raise AssertionError("create_driver must not shell out to kill processes")

    monkeypatch.setattr(chrome_driver, "_last_driver", None)
    monkeypatch.setattr(chrome_driver.uc, "Chrome", FakeDriver)
    monkeypatch.setattr(chrome_driver.os, "system", no_shell)

    first = chrome_driver.create_driver()
    second = chrome_driver.create_driver()

    assert first.quit_calls == 1
    assert second.quit_calls == 0
    assert chrome_driver._last_driver is second


def _recording_chrome(monkeypatch, fail_unless_binary=None):
    calls = []

    class FakeDriver:
        def quit(self):
            pass

    def fake_chrome(options=None, **kw):
        calls.append((options.binary_location, "--headless" in options.arguments))
        if fail_unless_binary is not None and options.binary_location != fail_unless_binary:
            raise TypeError("Binary Location Must be a String")
        return FakeDriver()

    monkeypatch.setattr(chrome_driver.uc, "Chrome", fake_chrome)
    monkeypatch.setattr(chrome_driver, "_last_driver", None)
    return calls


def test_create_driver_starts_with_the_known_chrome(monkeypatch, caplog):
    """The Docker sign-in's Chrome (GFMT_CHROME_BINARY) is used on the first
    try, instead of a default attempt that can't find it."""
    calls = _recording_chrome(monkeypatch, fail_unless_binary="/run/gfmt-browser/chrome")
    monkeypatch.setattr(chrome_driver, "find_chrome", lambda: "/run/gfmt-browser/chrome")

    with caplog.at_level(logging.WARNING, logger="chrome_driver"):
        chrome_driver.create_driver()

    assert calls == [("/run/gfmt-browser/chrome", False)]
    assert "failed" not in caplog.text


def test_create_driver_falls_back_to_its_own_search_without_a_known_chrome(monkeypatch):
    calls = _recording_chrome(monkeypatch)
    monkeypatch.setattr(chrome_driver, "find_chrome", lambda: None)

    chrome_driver.create_driver()

    assert calls == [("", False)]


def test_create_driver_error_lists_every_attempt(monkeypatch):
    def boom(options=None, **kw):
        raise Exception("cannot connect to chrome\nStacktrace: lots")

    monkeypatch.setattr(chrome_driver.uc, "Chrome", boom)
    monkeypatch.setattr(chrome_driver, "find_chrome", lambda: "/opt/chrome")

    with pytest.raises(Exception) as info:
        chrome_driver.create_driver()

    message = str(info.value)
    assert "found at /opt/chrome but would not start" in message
    assert message.count("cannot connect to chrome") == 3
    assert "Stacktrace" not in message
