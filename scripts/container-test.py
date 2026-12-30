#!/usr/bin/env python3
"""Runs the Docker image the ways people run it, and the ways it goes wrong:
HTTPS, Basic Auth, a read-only or full data folder, an update from an older
version, docker compose, a stop in the middle of something.

    scripts/container-test.py gfmt:smoke [name filter]

The tests run side by side. Prints one line per check, "ok" or "FAIL", and
exits non-zero if any failed. Needs docker with compose, openssl, and nothing
from pip.
"""

import base64
import concurrent.futures
import contextlib
import json
import os
import pathlib
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
RUN = f"gfmt-ct-{os.getpid()}"
IMAGE = ""
PUBLISHED = "ghcr.io/p6g9yhk6/googlefindmytools"
# Old enough to each have another data layout, see webui/device_store.py
OLD_VERSIONS = ("1.5.4", "2.2.0", "2.5.2")
MAX_SIZE_MB = 400
ANY_CERT = ssl._create_unverified_context()

failures: list[str] = []


def check(name, ok, got=None):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f": got {got!r}"), flush=True)
    if not ok:
        failures.append(name)


def sh(*args, ok=True, stdin=None, env=None, cwd=None):
    p = subprocess.run(args, input=stdin, capture_output=True, text=True, env=env, cwd=cwd, timeout=600)
    if ok and p.returncode:
        raise RuntimeError(f"{' '.join(args)[:300]}: {p.stdout}{p.stderr}")
    return p


class Container:
    """One container on its own port, gone at the end of its with block."""

    def __init__(self, name, *options, image=None, command=(), scheme="http", auth=None):
        self.name, self.scheme, self.auth = f"{RUN}-{name}", scheme, auth
        sh("docker", "run", "-d", "--name", self.name, "-p", "127.0.0.1::4321", "-e", "EID_UPLOAD=off",
           "-e", "UPDATE_CHECK=0", "--health-interval=2s", "--health-start-period=1s", *options, image or IMAGE, *command)
        self.find_port()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        sh("docker", "rm", "-f", self.name, ok=False)

    def find_port(self):
        # Docker picks another one at every start
        out = sh("docker", "port", self.name, "4321/tcp", ok=False).stdout
        self.port = out.strip().rpartition(":")[2]

    def get(self, path, form=None, scheme=None, timeout=20):
        req = urllib.request.Request(f"{scheme or self.scheme}://127.0.0.1:{self.port}{path}",
                                     data=urllib.parse.urlencode(form).encode() if form is not None else None)
        if self.auth:
            req.add_header("Authorization", "Basic " + base64.b64encode(self.auth.encode()).decode())
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=ANY_CERT) as r:
                return r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "replace")
        except (OSError, urllib.error.URLError) as e:
            return None, str(e)

    def up(self, seconds=60):
        """Waits for /health to answer anything, returns (status, body)."""
        end, last = time.monotonic() + seconds, (None, "")
        while time.monotonic() < end:
            last = self.get("/health", timeout=5)
            if last[0]:
                return last
            time.sleep(0.5)
        raise RuntimeError(f"{self.name} never answered: {last}\n{self.logs()[-3000:]}")

    def logs(self):
        p = sh("docker", "logs", self.name, ok=False)
        return p.stdout + p.stderr

    def docker_health(self, wanted, seconds=40):
        """What Docker's own HEALTHCHECK says, once it's `wanted` or time is up."""
        end, status = time.monotonic() + seconds, ""
        while time.monotonic() < end:
            status = sh("docker", "inspect", "-f", "{{.State.Health.Status}}", self.name).stdout.strip()
            if status == wanted:
                break
            time.sleep(1)
        return status

    def restart(self):
        sh("docker", "restart", "-t", "20", self.name)
        self.find_port()
        self.up()

    def python(self, code, *args):
        return sh("docker", "exec", "-i", "-w", "/app", self.name, "python", "-", *args,
                  stdin="import sys; sys.path.insert(0, '/app')\n" + code).stdout

    def fingerprint(self):
        pem = ssl.get_server_certificate(("127.0.0.1", int(self.port)))
        return pem, sh("openssl", "x509", "-noout", "-fingerprint", "-sha256", stdin=pem).stdout


@contextlib.contextmanager
def volume(name):
    name = f"{RUN}-{name}"
    sh("docker", "volume", "create", name)
    try:
        yield name
    finally:
        sh("docker", "volume", "rm", "-f", name, ok=False)


def pages_open(c, label):
    bad = {p: s for p in ("/", "/settings", "/tools", "/firmware", "/auth", "/logs") if (s := c.get(p)[0]) != 200}
    check(f"{label}: every page opens", not bad, bad)
    if bad and "Traceback" in (logs := c.logs()):
        print("     " + logs[logs.rindex("Traceback"):][-1500:].replace("\n", "\n     "), flush=True)


def test_https():
    with volume("https") as v, Container("https", "-v", f"{v}:/data", "-e", "HTTPS_ENABLED=1", scheme="https") as c:
        check("https: it starts with a certificate of its own", c.up()[0] == 200)
        pages_open(c, "https")
        check("https: plain HTTP isn't served next to it", c.get("/health", scheme="http")[0] is None)
        check("https: Docker calls it healthy", (h := c.docker_health("healthy")) == "healthy", h)
        first = c.fingerprint()[1]
        c.restart()
        check("https: a restart keeps the certificate", c.fingerprint()[1] == first)
        sh("docker", "rm", "-f", c.name)
        with Container("https-names", "-v", f"{v}:/data", "-e", "HTTPS_ENABLED=1",
                       "-e", "GFMT_TLS_SAN=nas.local,192.168.1.50", scheme="https") as c2:
            c2.up()
            pem, second = c2.fingerprint()
            text = sh("openssl", "x509", "-noout", "-text", stdin=pem).stdout
            check("https: new hostnames end up in the certificate",
                  second != first and "nas.local" in text and "192.168.1.50" in text, text[-800:])


def test_own_certificate():
    with tempfile.TemporaryDirectory() as d:
        sh("openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "10", "-subj", "/CN=own.example",
           "-keyout", f"{d}/key.pem", "-out", f"{d}/cert.pem")
        os.chmod(d, 0o755)
        os.chmod(f"{d}/key.pem", 0o644)
        options = ("-v", f"{d}:/certs:ro", "-e", "HTTPS_ENABLED=1", "-e", "GFMT_TLS_CERT_PATH=/certs/cert.pem")
        with Container("own-cert", *options, "-e", "GFMT_TLS_KEY_PATH=/certs/key.pem", scheme="https") as c:
            c.up()
            pem, _ = c.fingerprint()
            check("own certificate: it's the one being served",
                  pem.split() == pathlib.Path(f"{d}/cert.pem").read_text().split())
        with Container("no-key", *options, "-e", "GFMT_TLS_KEY_PATH=/certs/typo.pem", scheme="https") as c:
            code = sh("docker", "wait", c.name).stdout.strip()
            check("own certificate: a missing key stops it and the log says which file",
                  code != "0" and "/certs/typo.pem" in c.logs(), (code, c.logs()[-300:]))


def test_health():
    with volume("health") as v, Container("health", "-v", f"{v}:/data") as c:
        c.up()
        check("health: healthy over plain HTTP", (h := c.docker_health("healthy")) == "healthy", h)
        status, body = c.get("/auth/settings/yaml", {"yaml_text": "https_enabled: true"})
        saved = "https_enabled: true" in c.python("print(open('/data/config.yaml').read())")
        check("health: HTTPS can be switched on from the Config page", status == 200 and saved, (status, body[:300]))
        time.sleep(8)  # three checks in a row make it unhealthy
        check("health: still healthy before the restart that applies it",
              (h := c.docker_health("healthy", 1)) == "healthy", h)
        c.scheme = "https"
        c.restart()
        check("health: healthy after it, over HTTPS", (h := c.docker_health("healthy")) == "healthy", h)
        c.python("open('/data/devices.yaml', 'w').write('devices: {a: [')")
        c.get("/health")
        c.get("/metrics")
        check("health: a damaged devices.yaml makes it unhealthy", (h := c.docker_health("unhealthy")) == "unhealthy", h)
    with Container("health-auth", "-e", "HTTP_USER=me", "-e", "HTTP_PASSWORD=secret", auth="me:secret") as c:
        c.up()
        check("health: healthy with a password set", (h := c.docker_health("healthy")) == "healthy", h)


def test_read_only_data():
    with volume("ro") as v, Container("ro", "-v", f"{v}:/data:ro") as c:
        status, body = c.up()
        check("read-only data: /health says what's wrong", status == 503 and "not writable" in body, (status, body))
        pages_open(c, "read-only data")


def test_full_data():
    with Container("full", "--tmpfs", "/data:size=1m") as c:
        c.up()
        c.python("""
try:
    with open("/data/filler", "wb", buffering=0) as f:
        while True:
            f.write(b"x" * 4096)
except OSError as e:
    print(e)
""")
        pages_open(c, "full data")
        status, _ = c.get("/auth/settings/yaml", {"yaml_text": "phone_status: false"})
        check("full data: a save that can't be written isn't called saved",
              "phone_status" not in c.python("import os; print(os.path.exists('/data/config.yaml') and open('/data/config.yaml').read())")
              or status != 200, status)
        check("full data: it's still up", c.get("/health")[0] is not None)
        c.python("import os; os.remove('/data/filler')")
        status, _ = c.get("/auth/settings/yaml", {"yaml_text": "phone_status: false"})
        saved = c.python("print(open('/data/config.yaml').read())")
        check("full data: saving works again once there's room", status == 200 and "phone_status: false" in saved, saved)


# The real app, plus a route that hangs in a worker thread like a locate that
# Google never answers
STUCK = """
import runpy, time
import webui.main
from webui.deps import run_blocking

@webui.main.app.get("/stuck")
async def stuck():
    await run_blocking(lambda: time.sleep(60))

runpy.run_module("webui.serve", run_name="__main__")
"""


def stops_in_time(c, label):
    start = time.monotonic()
    sh("docker", "stop", "-t", "10", c.name)
    took = time.monotonic() - start
    code = sh("docker", "inspect", "-f", "{{.State.ExitCode}}", c.name).stdout.strip()
    check(f"stop: {label} exits by itself within 10 s", took < 9.5 and code != "137", (round(took, 1), code))


def test_stop():
    with Container("stop") as c:
        c.up()
        stops_in_time(c, "an idle container")
    with Container("stop-stuck", command=("python3", "-c", STUCK)) as c:
        c.up()
        with concurrent.futures.ThreadPoolExecutor(1) as pool:
            pool.submit(c.get, "/stuck", None, None, 30)
            time.sleep(2)
            stops_in_time(c, "one waiting for Google")


SEED = """
from webui.forwarders import config_store
config_store.set_device_config("upgrade-test", {"display_name": "Old Keys", "endpoints": [
    {"transport": "http", "type": "custom", "method": "POST", "url": "https://example.invalid/kept?a=1",
     "cron": "0 0 1 1 *", "headers": {"X-Kept": "yes"}, "body_type": "json", "body": "{}"}]})
from Auth import token_cache
token_cache.set_cached_value("username", "someone@example.invalid")
"""
READ = """
import json
from Auth import token_cache
from webui.forwarders import config_store
cfg = config_store.get_device_config("upgrade-test") or {}
ep = (cfg.get("endpoints") or [{}])[0]
print(json.dumps([cfg.get("display_name"), ep.get("url"), ep.get("cron"), ep.get("headers"), ep.get("body"),
                  token_cache.get_cached_value("username")]))
"""
KEPT = ["Old Keys", "https://example.invalid/kept?a=1", "0 0 1 1 *", {"X-Kept": "yes"}, "{}", "someone@example.invalid"]


def upgrade_from(version):
    with volume(f"from-{version}") as v:
        with Container(f"old-{version}", "-v", f"{v}:/data", image=f"{PUBLISHED}:{version}") as old:
            old.up(120)
            old.python(SEED)
        with Container(f"new-{version}", "-v", f"{v}:/data") as new:
            status = new.up()
            got = json.loads(new.python(READ).strip().splitlines()[-1])
            check(f"upgrade from {version}: endpoints and sign-in are still there", got == KEPT, got)
            check(f"upgrade from {version}: healthy", status[0] == 200, status)
            pages_open(new, f"upgrade from {version}")


def test_upgrade_old():
    upgrade_from(OLD_VERSIONS[0])


def test_upgrade_middle():
    upgrade_from(OLD_VERSIONS[1])


def test_upgrade_recent():
    upgrade_from(OLD_VERSIONS[2])


def compose(d, *args):
    return sh("docker", "compose", "-p", f"{RUN}-compose", "-f", f"{d}/docker-compose.yml", *args, ok=False, cwd=d)


def uncommented(text):
    """Every option switched on, the way someone editing the file would."""
    return re.sub(r"^(\s*)# (- (?:'?[A-Z][A-Z_]+=|firmware:/)|firmware:$)", r"\1\2", text, flags=re.M)


def test_compose():
    for name in ("docker-compose.yml", "docker-compose.dev.yml"):
        for label, change in (("as shipped", str), ("with every option on", uncommented)):
            with tempfile.TemporaryDirectory() as d:
                source = (ROOT / name).read_text()
                (pathlib.Path(d) / "docker-compose.yml").write_text(change(source))
                p = compose(d, "config", "--format", "json")
                check(f"compose: {name} {label} is valid", p.returncode == 0, p.stderr)
                if p.returncode or change is str:
                    continue
                env = json.loads(p.stdout)["services"]["web"]["environment"]
                wanted = set(re.findall(r"^\s*# - '?([A-Z][A-Z_]+)=", source, flags=re.M))
                check(f"compose: {name} passes on every option", len(wanted) > 30 and wanted <= set(env),
                      sorted(wanted - set(env)))
                place = json.loads(env["SEMANTIC_LOCATION_MAP"])
                check(f"compose: {name} keeps the quoted JSON whole", "Nest Mini - Living Room" in place, place)

    # The shipped file for real, on the image under test and a free port
    with tempfile.TemporaryDirectory() as d:
        text = (ROOT / "docker-compose.yml").read_text().replace(f"{PUBLISHED}:latest", IMAGE)
        text = text.replace('"4321:4321"', '"127.0.0.1::4321"')
        (pathlib.Path(d) / "docker-compose.yml").write_text(text)
        (pathlib.Path(d) / ".env").write_text("HTTP_USER=me\nHTTP_PASSWORD='pa$word #1'\nTZ=Europe/Zurich\n")
        try:
            p = compose(d, "up", "-d", "--wait", "--wait-timeout", "90")
            check("compose: up gets it healthy", p.returncode == 0, p.stderr[-500:])
            p = compose(d, "exec", "-T", "web", "sh", "-c", 'printf "%s|%s" "$HTTP_PASSWORD" "$TZ"')
            check("compose: a quoted password with a $ in .env arrives whole",
                  p.stdout == "pa$word #1|Europe/Zurich", p.stdout + p.stderr)
        finally:
            compose(d, "down", "-v")


def test_contents():
    found = sh("docker", "run", "--rm", IMAGE, "sh", "-c",
               "cd /app && find . \\( -name '.env' -o -name auth.yaml -o -name secrets.json -o -name .git "
               "-o -name node_modules -o -path ./webui/data -o -path ./webui/firmware \\) -prune -print").stdout.split()
    check("contents: nothing private and no leftovers in the image", found == [], found)
    # Written by the CI job before the build; anywhere else there's nothing to find
    leaked = sh("docker", "run", "--rm", IMAGE, "sh", "-c", "grep -rl gfmt-canary-value /app --exclude-dir=scripts || true").stdout
    check("contents: planted secrets didn't get in", leaked == "", leaked)
    size = int(sh("docker", "image", "inspect", "-f", "{{.Size}}", IMAGE).stdout) // 1_000_000
    print(f"     the image is {size} MB")
    check(f"contents: the image is under {MAX_SIZE_MB} MB", size < MAX_SIZE_MB, size)
    with Container("env", "-e", "PHONE_STATUS=0", "-e", "LOCATE_CONCURRENCY=lots") as c:
        c.up()
        # Read from a file next to the app, which .dockerignore could drop
        status, body = c.get("/firmware/zephyr-readme")
        check("contents: the Zephyr instructions are in the image", status == 200 and "west build" in body, status)
        c.python("open('/data/config.yaml', 'w').write('phone_status: true\\nlocate_concurrency: 3\\n')")
        got = c.python("from webui import settings_registry as s; print(s.effective('phone_status'), s.effective('locate_concurrency'))")
        check("contents: the environment wins, a typo in it falls back to the file", got.split() == ["False", "3"], got)


def main():
    global IMAGE
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    IMAGE = sys.argv[1]
    wanted = sys.argv[2] if len(sys.argv) > 2 else ""
    if not shutil.which("docker"):
        sys.exit("docker isn't here")
    tests = {n: f for n, f in globals().items() if n.startswith("test_") and wanted in n}

    def run(item):
        name, test = item
        try:
            test()
        except Exception as e:  # noqa: BLE001 - reported like a failed check
            check(f"{name} ran to its end", False, traceback.format_exc()[-3000:] + str(e)[-200:])

    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        list(pool.map(run, tests.items()))
    print(f"{len(failures)} check(s) failed" if failures else "All checks passed")
    sys.exit(1 if failures or not tests else 0)


if __name__ == "__main__":
    main()
