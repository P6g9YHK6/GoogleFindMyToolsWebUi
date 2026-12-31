#
#  GoogleFindMyTools - A set of tools to interact with the Google Find My API
#  Copyright © 2024 Leon Böttger. All rights reserved.
#
import logging
import os
import platform
import shutil

import undetected_chromedriver as uc

logger = logging.getLogger(__name__)

if platform.system() == "Linux" and platform.machine() in ("aarch64", "arm64"):
    # undetected_chromedriver always fetches the Intel driver on Linux, which
    # can't run here. Google has an ARM build under its own name.
    _set_platform_name = uc.Patcher._set_platform_name

    def _set_arm_platform_name(self):
        _set_platform_name(self)
        self.platform_name = "linux-arm64"

    uc.Patcher._set_platform_name = _set_arm_platform_name

_VERSION_MISMATCH_SIGNATURES = ("only supports Chrome version", "session not created")


def _version_mismatch_hint(e: Exception) -> str:
    """undetected_chromedriver (version_main=None below) auto-fetches
    whatever chromedriver build is newest, which can be ahead of a host's
    actual installed Chrome - Chrome's staged rollout vs. chromedriver's
    own release cadence. Selenium surfaces that as a "session not created:
    This version of ChromeDriver only supports Chrome version N" error,
    which otherwise reads like any other opaque failure in this chain.
    Detected here so it points at the two actual ways out instead of
    leaving the raw Selenium message to speak for itself."""
    if any(sig in str(e) for sig in _VERSION_MISMATCH_SIGNATURES):
        return (" This looks like a Chrome/chromedriver version mismatch - set "
                "GFMT_CHROME_BINARY to a specific Chrome executable, or use the "
                "Docker app instead (it downloads a matched Chrome build automatically).")
    return ""


def find_chrome():
    """Find Chrome executable using known paths and system commands."""
    env_path = os.environ.get("GFMT_CHROME_BINARY")
    if env_path and os.path.exists(env_path):
        return env_path

    possiblePaths = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\ProgramData\chocolatey\bin\chrome.exe",
        r"C:\Users\%USERNAME%\AppData\Local\Google\Chrome\Application\chrome.exe",
        "/usr/bin/google-chrome",
        "/usr/local/bin/google-chrome",
        "/opt/google/chrome/chrome",
        "/snap/bin/chromium",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    ]
    # Check predefined paths
    for path in possiblePaths:
        if os.path.exists(path):
            return path
    # Use system command to find Chrome
    try:
        if platform.system() == "Windows":
            chrome_path = shutil.which("chrome")
        else:
            chrome_path = shutil.which("google-chrome") or shutil.which("chromium")
        if chrome_path:
            return chrome_path
    except Exception as e:
        logger.warning("Error while searching system paths: %s", e)
    return None

def get_options():
    chrome_options = uc.ChromeOptions()
    chrome_options.add_argument("--start-maximized")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    return chrome_options

_last_driver = None


def create_driver():
    """Create a Chrome WebDriver with undetected_chromedriver."""
    global _last_driver
    if _last_driver is not None:
        try:
            _last_driver.quit()
        except Exception:
            pass
        _last_driver = None
    _last_driver = _create_driver()
    return _last_driver


def _create_driver():
    """Tries, in order: the Chrome find_chrome() knows about (GFMT_CHROME_BINARY,
    which the Docker sign-in sets to the Chrome it downloaded, then the usual
    install paths), undetected_chromedriver's own search, and headless. The
    known path goes first: undetected_chromedriver's search doesn't know the
    Docker download's location, so starting with it failed every time
    ("Binary Location Must be a String") and only the fallback worked."""
    chrome_path = find_chrome()
    failures = []

    def attempt(label: str, binary: str | None, headless: bool = False):
        chrome_options = get_options()
        if binary:
            chrome_options.binary_location = binary
        if headless:
            chrome_options.add_argument("--headless")
        try:
            driver = uc.Chrome(options=chrome_options, version_main=None)
        except Exception as e:
            logger.warning("ChromeDriver failed (%s): %s%s", label, e, _version_mismatch_hint(e))
            failures.append(f"{label}: {e}")
            return None
        logger.info("ChromeDriver started (%s)", label)
        return driver

    if chrome_path:
        driver = attempt(f"using {chrome_path}", chrome_path)
        if driver:
            return driver
    else:
        logger.warning("No Chrome executable found in known paths or GFMT_CHROME_BINARY.")

    driver = attempt("undetected_chromedriver's own Chrome search", None)
    if driver:
        return driver

    # Last resort: headless, still with the known Chrome when there is one
    driver = attempt("headless", chrome_path, headless=True)
    if driver:
        return driver

    details = "\n".join(f"- {f.splitlines()[0] if f else f}" for f in failures)
    raise Exception(
        "[ChromeDriver] Could not start Chrome. "
        + (f"Chrome was found at {chrome_path} but would not start." if chrome_path
           else "No Chrome was detected on this system.")
        + "\nAttempts:\n" + details + "\n"
        "If Chrome is installed, update it to the latest version, or set GFMT_CHROME_BINARY to its "
        "executable, or use the Docker app instead (it downloads a matched Chrome build automatically)."
    )

if __name__ == '__main__':
    create_driver()