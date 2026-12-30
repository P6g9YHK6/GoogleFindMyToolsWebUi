#!/usr/bin/env bash
# Fails unless every given image has both an Intel/AMD and an ARM build.
#
#   scripts/check-image-platforms.sh ghcr.io/owner/image:tag [...]
set -euo pipefail

for image in "$@"; do
    platforms=$(docker buildx imagetools inspect --raw "$image" |
        python3 -c 'import json, sys; print(*(m["platform"]["architecture"] for m in json.load(sys.stdin).get("manifests", [])))')
    for wanted in amd64 arm64; do
        [[ " $platforms " == *" $wanted "* ]] || { echo "$image has no $wanted build: ${platforms:-nothing}"; exit 1; }
    done
    echo "$image: amd64 and arm64"
done
