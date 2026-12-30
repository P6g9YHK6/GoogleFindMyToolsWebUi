#!/usr/bin/env python3
"""Installs the sign-in browser the way the Config page does and opens a page
in it, without an account. Runs inside the image:

    docker run --rm --shm-size=1g --tmpfs /run/gfmt-browser:rw,exec,nosuid,size=1g \\
        -v "$PWD/scripts:/checks:ro" gfmt:smoke python3 /checks/signin-stack-test.py
"""

import asyncio
import os
import subprocess
import sys
import urllib.request

sys.path.insert(0, "/app")
from webui import browser_stack  # noqa: E402


async def main():
    async def progress(phase, message, percent, *args, **kwargs):
        print(f"{percent:3}% {message}", flush=True)

    await browser_stack.install_x_stack(progress)
    chrome = await browser_stack.download_chrome(progress)
    print(subprocess.run([chrome, "--version"], capture_output=True, text=True, check=True).stdout.strip())
    await browser_stack.start_x_stack(progress)

    page = urllib.request.urlopen("http://127.0.0.1:6901/vnc.html", timeout=10).read()
    assert b"noVNC" in page, "the viewer isn't served"

    os.environ["GFMT_CHROME_BINARY"] = chrome
    import chrome_driver

    try:
        driver = await asyncio.to_thread(chrome_driver.create_driver)
    except Exception:
        # The driver only says it can't reach the browser, the browser knows why
        by_hand = subprocess.Popen([chrome, "--no-sandbox", "--disable-dev-shm-usage", "--user-data-dir=/tmp/by-hand",
                                    "--remote-debugging-port=9333", "about:blank"],
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        await asyncio.sleep(8)
        print(f"Chrome started by hand, exit code {by_hand.poll()}:")
        by_hand.kill()
        print(by_hand.communicate()[0][-4000:])
        raise
    await asyncio.to_thread(driver.get, "data:text/html,<title>ready</title>")
    assert driver.title == "ready", driver.title
    print(f"The browser opens pages, driver {driver.capabilities['chrome']['chromedriverVersion'].split()[0]}")
    await asyncio.to_thread(driver.quit)

    left = await browser_stack.teardown()
    assert not left, f"didn't stop: {left}"
    # A second sign-in has to reuse what's there
    assert await browser_stack.download_chrome() == chrome
    print("All checks passed")


asyncio.run(main())
