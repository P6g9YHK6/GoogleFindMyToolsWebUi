"""docker/web/healthcheck.py isn't part of the webui/ package (it's a
standalone script Docker execs directly, excluded from the coverage floor -
see pyproject.toml's [tool.coverage.run]) but it gained real branching logic
once HTTPS_ENABLED existed, so it's worth a light test rather than relying
on production to be the first place a bug in it shows up."""

import importlib.util
import pathlib
import ssl
import urllib.error

import pytest

from webui import config

_HEALTHCHECK_PATH = pathlib.Path(__file__).resolve().parents[1] / "docker" / "web" / "healthcheck.py"


def _load_healthcheck():
    spec = importlib.util.spec_from_file_location("_healthcheck_under_test", _HEALTHCHECK_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_scheme_and_context_is_plain_http_by_default():
    healthcheck = _load_healthcheck()

    scheme, context = healthcheck._scheme_and_context(False)
    assert scheme == "http"
    assert context is None


def test_scheme_and_context_disables_verification_for_https():
    healthcheck = _load_healthcheck()

    scheme, context = healthcheck._scheme_and_context(True)
    assert scheme == "https"
    assert isinstance(context, ssl.SSLContext)
    assert context.check_hostname is False
    assert context.verify_mode == ssl.CERT_NONE


class _Answer:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


@pytest.mark.parametrize("served", ["http", "https"])
@pytest.mark.parametrize("setting", [True, False])
def test_healthy_whichever_scheme_the_server_started_with(monkeypatch, served, setting):
    """Saving HTTPS on the Config page only applies after a restart, the
    container must not turn unhealthy until then."""
    monkeypatch.setattr(config, "HTTPS_ENABLED", setting)
    healthcheck = _load_healthcheck()

    def urlopen(url, **kwargs):
        if url.split(":")[0] != served:
            raise urllib.error.URLError("wrong scheme")
        return _Answer()

    monkeypatch.setattr(healthcheck.urllib.request, "urlopen", urlopen)
    assert healthcheck._check() is True


def test_unhealthy_when_the_app_says_so_or_nothing_answers(monkeypatch):
    healthcheck = _load_healthcheck()

    def says_503(url, **kwargs):
        raise urllib.error.HTTPError(url, 503, "unhealthy", None, None)

    def nothing(url, **kwargs):
        raise urllib.error.URLError("refused")

    for urlopen in (says_503, nothing):
        monkeypatch.setattr(healthcheck.urllib.request, "urlopen", urlopen)
        assert healthcheck._check() is False
