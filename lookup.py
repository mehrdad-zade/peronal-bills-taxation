"""
Property Tax, Utility & Rogers Billing — entrypoint.
Run:  python3 lookup.py  (or  ./run.sh)
"""

import time
from playwright.sync_api import sync_playwright

import browser as chrome
from config import PROPERTIES, UTILITY
from property_tax import process_property
from utility import process_utility
from rogers import run as run_rogers
from fido import run as run_fido

DASHBOARD_URL = "http://127.0.0.1:5000"


def main():
    print("\nLaunching Chrome...")
    chrome.launch_chrome()

    with sync_playwright() as p:
        _, context = chrome.connect(p)

        pages = []

        # Rogers first (interactive — needs user input for 2FA)
        pages.append(run_rogers(context))

        # Fido billing (interactive — may need 2FA)
        pages.append(run_fido(context))

        # Property tax tabs (automated)
        for prop in PROPERTIES:
            pages.append(process_property(context, prop))

        # Utility tab (automated)
        pages.append(process_utility(context, UTILITY))

        # Dashboard tab — wait for Flask to be ready then open in same window
        print("\n  -> Opening billing dashboard...")
        dash_page = context.new_page()
        for _ in range(10):
            try:
                dash_page.goto(DASHBOARD_URL, wait_until="domcontentloaded", timeout=3000)
                if "localhost" in dash_page.url:
                    break
            except Exception:
                time.sleep(1)
        pages.append(dash_page)

        # Bring dashboard to front
        dash_page.bring_to_front()
        print("\nAll tabs loaded in the same Chrome window.")
        # Don't call browser.close() — Chrome stays open after script exits


if __name__ == "__main__":
    main()


