#!/usr/bin/env bash
# Waits until "Lint and test" has passed on a commit, and fails if it didn't.
# Publishing an image or a release goes through this first.
#
#   scripts/wait-for-tests.sh <sha> <ref>
#
# A commit that only touched docs has no run (test.yml filters on paths), so
# one is started on the ref when none shows up. Needs GH_TOKEN with
# actions: write, and GH_REPO.
set -euo pipefail

sha=${1:?usage: $0 sha ref}
ref=${2:?usage: $0 sha ref}
: "${GH_REPO:?}"

# One "id status conclusion" line per run of this commit, newest first
runs() {
    gh run list --workflow test.yml --commit "$sha" --json databaseId,status,conclusion \
        -q '.[] | "\(.databaseId) \(.status) \(.conclusion)"'
}
appears() {
    for _ in $(seq "$1"); do
        [ -n "$(runs)" ] && return
        sleep 5
    done
    return 1
}

if ! appears "${APPEAR_TRIES:-18}"; then
    echo "Lint and test hasn't run on ${sha:0:7}, starting it on $ref"
    gh workflow run test.yml --ref "$ref"
    if ! appears 24; then
        # The branch moved on, and the run belongs to the newer commit
        echo "::error::No Lint and test run for ${sha:0:7}. If $ref has newer commits, theirs is the one to publish."
        exit 1
    fi
fi

# Any passed run will do: the same commit can have one for main and one for
# its tag, or a failed one somebody started again.
while :; do
    all=$(runs)
    if grep -q ' success$' <<< "$all"; then
        echo "Lint and test passed on ${sha:0:7}"
        exit 0
    fi
    if ! grep -qv ' completed ' <<< "$all"; then
        echo "::error::Lint and test didn't pass on ${sha:0:7}, nothing gets published"
        echo "$all"
        exit 1
    fi
    sleep 10
done
