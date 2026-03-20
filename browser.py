import subprocess
import time

DEBUG_PORT = 9222
CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
USER_DATA_DIR = "/tmp/chrome-property-tax"


def launch_chrome():
    """Start Chrome with remote debugging enabled."""
    subprocess.Popen(
        [
            CHROME_PATH,
            f"--remote-debugging-port={DEBUG_PORT}",
            "--start-maximized",
            "--no-first-run",
            "--no-default-browser-check",
            f"--user-data-dir={USER_DATA_DIR}",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(2)  # Give Chrome time to open the debug port


def connect(playwright):
    """Connect Playwright to the already-running Chrome instance via CDP."""
    browser = playwright.chromium.connect_over_cdp(f"http://localhost:{DEBUG_PORT}")
    context = browser.contexts[0]
    return browser, context
