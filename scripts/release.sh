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
run_for_sha() {
    gh run list -R "$repo" --workflow test.yml --commit "$sha" --json databaseId,status,conclusion \
        -q '.[0] // empty | "\(.databaseId) \(.status) \(.conclusion)"'
}
ci=$(run_for_sha)
# A commit that only touched docs has no run of its own (test.yml filters on
# paths): start one on main, which is this commit, and wait for it.
if [ -z "$ci" ]; then
    echo "Lint and test hasn't run on ${sha:0:7}, starting it"
    gh workflow run test.yml -R "$repo" --ref main
    for _ in $(seq 1 30); do
        ci=$(run_for_sha)
        [ -n "$ci" ] && break
        sleep 5
    done
    [ -n "$ci" ] || die "the Lint and test run for ${sha:0:7} never showed up"
fi
read -r run status conclusion <<< "$ci"
if [ "$status" != completed ]; then
    echo "Waiting for Lint and test on ${sha:0:7}"
    gh run watch -R "$repo" "$run" --exit-status >/dev/null || die "Lint and test failed on ${sha:0:7}"
    conclusion=$(gh run view -R "$repo" "$run" --json conclusion -q .conclusion)
fi
[ "$conclusion" = success ] || die "Lint and test on ${sha:0:7} is '$conclusion'"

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
