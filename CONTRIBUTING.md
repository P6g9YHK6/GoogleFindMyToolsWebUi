# Contributing

Bug reports, ideas and pull requests are welcome. For anything bigger than a small fix (a new feature, a behaviour change, a new setting), open an issue first so we can agree on the approach. Everyone taking part follows the [code of conduct](CODE_OF_CONDUCT.md).

## Building

```sh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-web.txt -r requirements-dev.txt
npm ci && npm run build      # the web UI's CSS, JS, fonts and vendored libraries
```

Run the web app with `uvicorn webui.main:app --reload`, or the whole image with `docker compose -f docker-compose.dev.yml up --build`. `DEMO_MODE=1` starts it with made-up devices and no Google account. [ARCHITECTURE.md](ARCHITECTURE.md) explains how the pieces fit.

## Before opening a pull request

```sh
ruff check .     # must pass
mypy webui       # must pass
pytest           # must pass, coverage of webui/ stays at 80% or more
```

Changed a template, a script or a style? With the app running in demo mode (`DEMO_MODE=1`), `node scripts/ui/run.mjs` clicks through all of it in Chrome; add a name, like `node scripts/ui/run.mjs http://127.0.0.1:4321 endpoints`, to run only part of it.

CI runs all of these, plus a Docker image test, axe-core, actionlint, the frontend build, a check that `requirements.lock` is current and pip-audit. There is a `.pre-commit-config.yaml` if you'd rather catch lint issues before committing (`pip install pre-commit && pre-commit install`).

Add tests for new behaviour. `tests/conftest.py` explains the mocking patterns most tests use ("patch where it's looked up").

## Dependencies

`requirements.txt` and `requirements-web.txt` are the source of truth, with loose version ranges. `requirements.lock` pins and hashes both for the Docker image, so a rebuild of the same commit gets the same versions. CI tests the lock on Python 3.11, like the image, and the ranges as they resolve today on the newest Python. Regenerate it with [uv](https://docs.astral.sh/uv/) whenever a `requirements*.txt` changes, in the same pull request:

```sh
uv pip compile requirements.txt requirements-web.txt -o requirements.lock --python-version 3.11.5 --generate-hashes
```

Dependabot's pull requests get the lock regenerated and are merged by a workflow once the tests pass, except major versions, which wait for a review.

Images and releases are only published once Lint and test has passed on their commit. A weekly run repeats the tests and also builds the firmware and installs the sign-in browser, since those download whatever is current that day.

## Releases

Everything lands on `main`, and every push there builds the `:dev` image once "Lint and test" has passed. The next version and the changelog come from the commit types (`cliff.toml`): `feat:` bumps the minor version, `fix:`, `docs:` and the rest the patch, and `feat!:` or a `BREAKING CHANGE:` line the major. Breaking means someone upgrading has to change something: a renamed or removed environment variable, a config.yaml format change, a new volume path.

From an up to date `main` whose tests passed:

```sh
scripts/release.sh          # version from the commits
scripts/release.sh minor    # or force major, minor or patch
scripts/release.sh 2.0.0    # or an exact version
```

It shows the changelog, then on `y` commits `CHANGELOG.md`, tags `vX.Y.Z` and pushes. The tag builds the `:X.Y.Z`, `:X.Y`, `:X` and `:latest` images and creates the GitHub Release.

## Style

- Match the surrounding code; `.editorconfig` covers the basics. Comments explain why, especially where a past bug, a platform quirk or a deliberate trade-off isn't obvious from the code
- Commit messages: a type, then one sentence in sentence case (`fix: Keep the map position after a locate`), no body
- Keep pull requests focused on one thing
- Contributions are under the [GPL-3.0](LICENSE), same as the rest of the project
