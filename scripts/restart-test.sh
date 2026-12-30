#!/usr/bin/env bash
# Saves settings in a container, restarts it, then replaces it with a new one
# on the same volume, the way an update does. Everything has to still be there.
#
#   scripts/restart-test.sh gfmt:smoke
set -euo pipefail

image=${1:?usage: $0 image}
name=gfmt-restart-$$
trap 'docker rm -f "$name" > /dev/null 2>&1 || true; docker volume rm "$name" > /dev/null 2>&1 || true' EXIT

start() { docker run -d --name "$name" -v "$name:/data" -e EID_UPLOAD=off "$image" > /dev/null; }
# Runs inside the container, so no port has to be free
ask() { docker exec -i "$name" python - "$@"; }

wait_for_health() {
    for _ in $(seq 60); do
        if ask 2> /dev/null <<< 'import urllib.request as u; u.urlopen("http://127.0.0.1:4321/health")'; then return; fi
        sleep 1
    done
    echo "FAIL $1: it never got healthy"
    docker logs "$name" 2>&1 | tail -30
    exit 1
}

check() {
    wait_for_health "$1"
    ask "$1" << 'EOF'
import sys
import urllib.request

sys.path.insert(0, "/app")
from webui.forwarders import config_store

endpoints = (config_store.get_device_config("restart-test") or {}).get("endpoints", [])
page = urllib.request.urlopen("http://127.0.0.1:4321/auth").read().decode()
ok = "Restart Kitchen" in page and [e["url"] for e in endpoints] == ["https://example.invalid/kept"]
print(("ok   " if ok else "FAIL ") + sys.argv[1] + ("" if ok else f": {endpoints}"))
sys.exit(not ok)
EOF
}

start
wait_for_health "first start"
ask << 'EOF'
import sys
from urllib.parse import urlencode
from urllib.request import urlopen

text = "semantic_location_map: {Restart Kitchen: {latitude: 47.5, longitude: 8.5, altitude: 400}}"
urlopen("http://127.0.0.1:4321/auth/settings/yaml", urlencode({"yaml_text": text}).encode()).read()

# The Forwarding page needs a Google account, so this goes in below it
sys.path.insert(0, "/app")
from webui.forwarders import config_store
config_store.set_device_config("restart-test", {"display_name": "", "endpoints": [
    {"transport": "http", "method": "GET", "url": "https://example.invalid/kept", "cron": "0 0 1 1 *"}]})
EOF
check "saved"
docker restart -t 20 "$name" > /dev/null
check "kept after a restart"
docker rm -f "$name" > /dev/null
start
check "kept in a new container"
