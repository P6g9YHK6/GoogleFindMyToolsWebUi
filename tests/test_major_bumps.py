"""scripts/major-bumps.py decides which Dependabot pull requests get merged
without anyone looking at them."""

import importlib.util
import pathlib

import pytest

_PATH = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "major-bumps.py"
_spec = importlib.util.spec_from_file_location("major_bumps", _PATH)
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)

A, B = "a" * 40, "b" * 40


@pytest.mark.parametrize("path, old, new, expected", [
    ("requirements-web.txt", "croniter>=7.0.0", "croniter>=8.0.0", ["croniter 7 -> 8"]),
    ("requirements-web.txt", "croniter>=8.0.0", "croniter>=8.1.0", []),
    ("requirements-web.txt", "uvicorn[standard]>=0.57.0", "uvicorn[standard]>=1.0.0", ["uvicorn 0 -> 1"]),
    ("package.json", '    "esbuild": "^0.28.1",', '    "esbuild": "^0.28.2",', []),
    ("package.json", '    "leaflet": "1.9.4"', '    "leaflet": "2.0.0"', ["leaflet 1 -> 2"]),
    ("docker/web/Dockerfile", "FROM node:20-slim AS assets", "FROM node:22-slim AS assets", ["node 20 -> 22"]),
    (".github/workflows/a.yml", f"        uses: actions/checkout@{A} # v7", f"        uses: actions/checkout@{B} # v8",
     ["actions/checkout 7 -> 8"]),
    (".github/workflows/a.yml", f"        uses: actions/checkout@{A} # v7.0.1",
     f"        uses: actions/checkout@{B} # v7.1.0", []),
    # Rewritten with the rest of the lock, chosen by nobody
    ("requirements.lock", "idna==3.1 \\", "idna==4.0 \\", []),
])
def test_major_bumps(path, old, new, expected):
    diff = f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n@@ -1 +1 @@\n-{old}\n+{new}\n"
    assert _module.major_bumps(diff) == expected


def test_a_new_dependency_needs_a_look():
    diff = "--- a/requirements.txt\n+++ b/requirements.txt\n@@ -1 +1,2 @@\n+something>=1.0\n"
    assert _module.major_bumps(diff) == ["something ? -> 1"]
