#!/usr/bin/env bash
# Cuts a release from main: writes CHANGELOG.md, commits it, tags vX.Y.Z and
# pushes both. The tag push does the rest: .github/workflows/release.yml makes
# the GitHub Release and docker-publish.yml builds :X.Y.Z, :X.Y, :X and :latest.
#
#   scripts/release.sh          next version from the commit prefixes (cliff.toml)
#   scripts/release.sh minor    force a major, minor or patch bump
#   scripts/release.sh 1.0.0    exact version
#
# Needs uv (git-cliff runs through uvx) and an authenticated gh.
set -euo pipefail

die() { echo "release: $*" >&2; exit 1; }
cliff() { uvx -q git-cliff@2.14.2 "$@"; }

cd "$(git rev-parse --show-toplevel)"
# gh picks the upstream fork remote on its own when there is one, so point it
# at origin explicitly.
repo=$(git remote get-url origin | sed -E 's#^.*github\.com[:/]##; s#\.git$##')

[ "$(git branch --show-current)" = main ] || die "releases are cut from main"
[ -z "$(git status --porcelain)" ] || die "working tree isn't clean"
git fetch -q origin main --tags
[ "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)" ] || die "main isn't in sync with origin/main, pull or push first"

case "${1:-}" in
    "") version=$(cliff --bumped-version) ;;
    major|minor|patch) version=$(cliff --bumped-version --bump "$1") ;;
    *) version="v${1#v}" ;;
esac
[[ "$version" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "'$version' isn't a vX.Y.Z version"
git rev-parse -q --verify "refs/tags/$version" >/dev/null && die "$version already exists"

# The tag ships whatever HEAD is, so the tests have to have passed on it, not
# just on some earlier commit.
sha=$(git rev-parse HEAD)
ci=$(gh run list -R "$repo" --workflow test.yml --commit "$sha" --json status,conclusion -q '.[0] | "\(.status) \(.conclusion)"')
[ "$ci" = "completed success" ] || die "Lint and test on ${sha:0:7} is '${ci:-not run}', wait for it to pass"

echo "Releasing $version (last release: $(git describe --tags --abbrev=0 2>/dev/null || echo none))"
echo
cliff --unreleased --tag "$version" --strip header
read -rp "Push $version? [y/N] " answer
[ "$answer" = y ] || die "aborted, nothing changed"

cliff --tag "$version" -o CHANGELOG.md
git add CHANGELOG.md
git commit -q -m "release: $version"
git tag -a "$version" -m "$version"
# Atomic so a rejected main push doesn't leave a tag on origin pointing at a
# commit that never landed.
git push -q --atomic origin main "$version"
echo "Pushed $version: https://github.com/$repo/actions"
