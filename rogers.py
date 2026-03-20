"""
Rogers Billing Scraper
Logs in to Rogers, navigates to billing history, and saves data to rogers_data.json.
Designed to run inside the shared Chrome window alongside other tabs.
"""

import json
import time
from datetime import datetime

from playwright.sync_api import sync_playwright

from config import ROGERS_EMAIL, ROGERS_PASSWORD, ROGERS_HOME_URL, ROGERS_PAYMENT_HISTORY_URL, ROGERS_DATA_FILE


# ---------------------------------------------------------------------------
# Interaction helpers
# ---------------------------------------------------------------------------

def _click_first(page, selectors, timeout=3000):
    """Click the first visible element matching any selector. Returns True on success."""
    for sel in selectors:
        try:
            el = page.locator(sel).first
            el.wait_for(state="visible", timeout=timeout)
            el.click()
            return True
        except Exception:
            continue
    return False


def _fill_first(page, selectors, value, timeout=5000):
    """Fill the first visible input matching any selector. Returns True on success."""
    for sel in selectors:
        try:
            el = page.locator(sel).first
            el.wait_for(state="visible", timeout=timeout)
            el.fill(value)
            return True
        except Exception:
            continue
    return False


def _any_visible(page, selectors, timeout=2000):
    for sel in selectors:
        try:
            if page.locator(sel).first.is_visible(timeout=timeout):
                return True
        except Exception:
            continue
    return False


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------

def sign_in(page, email, password):
    print("  -> Navigating to Rogers...")
    page.goto(ROGERS_HOME_URL, wait_until="domcontentloaded")
    time.sleep(2)

    if _is_logged_in(page):
        print("  OK  Already signed in — skipping login")
        return

    print("  -> Clicking Sign In...")
    clicked = _click_first(page, [
        "a:has-text('Sign in')",
        "a:has-text('Sign In')",
        "button:has-text('Sign in')",
        "button:has-text('Sign In')",
        "[aria-label='Sign in']",
        "a[href*='sign-in']",
        "a[href*='signin']",
    ])
    if not clicked:
        page.goto("https://id.rogers.com/", wait_until="domcontentloaded")
    time.sleep(2)

    # A brand-selection dropdown may appear — choose MyRogers
    print("  -> Checking for brand dropdown...")
    _click_first(page, [
        "li:has-text('MyRogers')",
        "a:has-text('MyRogers')",
        "button:has-text('MyRogers')",
        "[data-value='myrogers']",
        "[aria-label*='MyRogers']",
    ], timeout=3000)
    time.sleep(1)

    print("  -> Entering email...")
    if not _fill_first(page, [
        "input[type='email']",
        "input[name='email']",
        "input[name='username']",
        "input[id='username']",
        "input[autocomplete='email']",
        "input[autocomplete='username']",
        "input[placeholder*='email' i]",
    ], email):
        raise RuntimeError("Could not find email input field")

    _click_first(page, [
        "button:has-text('Next')",
        "button:has-text('Continue')",
        "button[type='submit']",
        "input[type='submit']",
    ])
    page.wait_for_load_state("domcontentloaded")
    time.sleep(2)

    print("  -> Entering password...")
    if not _fill_first(page, [
        "input[type='password']",
        "input[name='password']",
        "input[autocomplete='current-password']",
    ], password):
        raise RuntimeError("Could not find password input field")

    _click_first(page, [
        "button[type='submit']",
        "button:has-text('Sign in')",
        "button:has-text('Sign In')",
        "button:has-text('Log in')",
        "input[type='submit']",
    ])
    page.wait_for_load_state("domcontentloaded")
    time.sleep(3)
    print(f"  OK  Credentials submitted")


# ---------------------------------------------------------------------------
# 2FA — wait silently for the user to complete it in the browser
# ---------------------------------------------------------------------------

LOGGED_IN_SIGNALS = [
    "rogers.com/account",
    "rogers.com/dashboard",
    "rogers.com/overview",
    "rogers.com/consumer/self-serve",
]


def _is_logged_in(page):
    # URL-based
    if any(s in page.url for s in LOGGED_IN_SIGNALS):
        return True
    # DOM-based: email visible in the header means we're on the homepage but logged in
    if "rogers.com" in page.url:
        try:
            if page.locator(f"text={ROGERS_EMAIL}").first.is_visible(timeout=1500):
                return True
        except Exception:
            pass
        # If there's no Sign In button, we're probably logged in
        try:
            has_signin = page.locator(
                "a:has-text('Sign in'), button:has-text('Sign in'), "
                "a:has-text('Sign In'), button:has-text('Sign In')"
            ).first.is_visible(timeout=1500)
            if not has_signin:
                return True
        except Exception:
            pass
    return False


def handle_2fa(page):
    """If a 2FA screen appears, select email, click Send, then wait for the
    user to complete the verification in the browser (no terminal prompt)."""
    mfa_signals = [
        "input[name='mfaCode']",
        "input[name='otpCode']",
        "input[placeholder*='code' i]",
        "[data-testid*='mfa']",
        "text=verification code",
        "text=Verification code",
        "text=two-step",
        "text=Two-step",
    ]
    if not _any_visible(page, mfa_signals, timeout=4000):
        print("  OK  No 2FA prompt")
        return

    print("  -> 2FA screen detected — selecting email delivery...")
    _click_first(page, [
        "button:has-text('Email')",
        "label:has-text('Email')",
        "[data-value='email']",
        "input[value='email']",
        "li:has-text('email')",
    ], timeout=3000)
    time.sleep(1)

    _click_first(page, [
        "button:has-text('Send')",
        "button:has-text('Send code')",
        "button:has-text('Continue')",
        "button:has-text('Next')",
        "button[type='submit']",
    ], timeout=3000)

    print("  !! Please enter the verification code in the browser.")
    print("  Waiting up to 5 minutes for you to complete 2FA...")

    # Poll until the page navigates away from the 2FA screen
    deadline = time.time() + 300  # 5 minutes
    while time.time() < deadline:
        time.sleep(2)
        if _is_logged_in(page):
            break
        if not _any_visible(page, mfa_signals, timeout=500):
            # 2FA form gone — assume success
            break
    else:
        raise RuntimeError("Timed out waiting for 2FA completion")

    page.wait_for_load_state("domcontentloaded")
    print("  OK  2FA complete")


# ---------------------------------------------------------------------------
# Billing navigation
# ---------------------------------------------------------------------------

PAYMENT_HISTORY_URL = ROGERS_PAYMENT_HISTORY_URL


def go_to_billing(page):
    print("  -> Navigating to Payment History...")
    page.goto(PAYMENT_HISTORY_URL, wait_until="domcontentloaded", timeout=20000)
    time.sleep(3)
    print(f"  OK  Payment History page loaded ({page.url})")


# ---------------------------------------------------------------------------
# Data extraction — paginated table with columns: Date, Type, Amount
# ---------------------------------------------------------------------------

ROW_EXTRACT_JS = """
    () => {
        const rows = [];
        const AMT_RE = /\\$?([\\d,]+\\.\\d{2})/;

        // Rogers renders the date as <th class="ds-table-column-date"> inside tbody rows,
        // not <td> — so generic td/role=cell selectors miss it entirely.
        // Target rows inside tbody[role="rowgroup"] and read by column class.
        const trs = document.querySelectorAll(
            'tbody[role="rowgroup"] tr[role="row"], ' +
            'tbody tr[ds-table-row]'
        );

        for (const tr of trs) {
            const dateEl   = tr.querySelector('.ds-table-column-date');
            const typeEl   = tr.querySelector('.ds-table-column-type');
            const amountEl = tr.querySelector('.ds-table-column-amount');
            const detailEl = tr.querySelector('.ds-table-column-activity');
            const refEl    = tr.querySelector('.ds-table-column-id');

            if (!dateEl || !amountEl) continue;

            const date   = dateEl.innerText.trim();
            const amount = amountEl.innerText.trim();

            if (!/\\d{4}/.test(date)) continue;
            const amtMatch = amount.match(AMT_RE);
            if (!amtMatch) continue;

            rows.push({
                date:      date,
                type:      typeEl      ? typeEl.innerText.trim()   : '',
                amount:    parseFloat(amtMatch[1].replace(/,/g, '')),
                details:   detailEl    ? detailEl.innerText.trim() : '',
                reference: refEl       ? refEl.innerText.trim()    : '',
            });
        }
        return rows;
    }
"""


def _scrape_current_page(page):
    """Scroll the page and extract table rows."""
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    time.sleep(0.5)
    page.evaluate("window.scrollTo(0, 0)")
    time.sleep(0.5)
    return page.evaluate(ROW_EXTRACT_JS)


def extract_bills(page):
    print("  -> Extracting Payment History (all pages)...")

    # Wait for the Angular SPA to finish rendering
    time.sleep(3)
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    time.sleep(2)
    page.evaluate("window.scrollTo(0, 0)")
    time.sleep(1)

    all_bills = []
    page_num = 1

    while True:
        print(f"     Page {page_num}...", end=" ", flush=True)
        rows = _scrape_current_page(page)
        print(f"{len(rows)} rows")
        all_bills.extend(rows)

        # Try to click the Next page button (disabled ones have aria-disabled="true")
        next_clicked = _click_first(page, [
            "button[aria-label='Next page']:not([disabled])",
            "button[aria-label='Next page']:not([aria-disabled='true'])",
        ], timeout=2000)

        if not next_clicked:
            break

        page.wait_for_load_state("domcontentloaded")
        time.sleep(1.5)
        page_num += 1

    print(f"  OK  Found {len(all_bills)} total records across {page_num} page(s)")
    if not all_bills:
        print("  !   0 rows — check rogers_debug.html to inspect the actual DOM structure")
    return all_bills


# ---------------------------------------------------------------------------
# Main — accepts a shared browser context so Rogers opens in the same window
# ---------------------------------------------------------------------------

def run(context):
    """Scrape Rogers billing into rogers_data.json using an existing browser context."""
    if not ROGERS_EMAIL or not ROGERS_PASSWORD:
        raise ValueError("ROGERS_EMAIL and ROGERS_PASSWORD must be set in .env")

    print("\n" + "=" * 50)
    print("  Rogers Billing Scraper")
    print("=" * 50)

    page = context.new_page()
    sign_in(page, ROGERS_EMAIL, ROGERS_PASSWORD)
    handle_2fa(page)
    go_to_billing(page)
    bills = extract_bills(page)

    data = {
        "bills": bills,
        "scraped_at": datetime.now().isoformat(),
    }
    ROGERS_DATA_FILE.write_text(json.dumps(data, indent=2))
    print(f"\n  OK  Saved {len(bills)} records to {ROGERS_DATA_FILE.name}")
    return page


def main():
    from browser import launch_chrome, connect
    print("\nLaunching Chrome...")
    launch_chrome()
    with sync_playwright() as p:
        _, context = connect(p)
        run(context)


if __name__ == "__main__":
    main()
