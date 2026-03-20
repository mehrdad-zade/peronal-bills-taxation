"""
Fido Billing Scraper
- Navigates to Fido via SSO (session-based, no form filling needed)
- Selects account from FIDO_ACCOUNT_NUMBER env var
- Reads bill from viewInvoiceDetail iframe
- Iterates Digital Bill dropdown for all available periods
- Saves structured data to fido_data.json
"""

import json
import re
import time
from datetime import datetime

from playwright.sync_api import sync_playwright

from config import FIDO_EMAIL, FIDO_PASSWORD, FIDO_ACCOUNT_NUMBER, FIDO_HOME_URL, FIDO_DATA_FILE

VIEW_BILL_URL = "https://www.fido.ca/self-serve/view-bill"
SIGN_IN_URL   = "https://www.fido.ca/profile/signin?icid=F_WIR_CNV_5MXNM5"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _click_first(page, selectors, timeout=4000):
    for sel in selectors:
        try:
            el = page.locator(sel).first
            el.wait_for(state="visible", timeout=timeout)
            el.click()
            return True
        except Exception:
            continue
    return False


def _is_logged_in(page):
    url = page.url
    if "self-serve" in url:
        return True
    if "fido.ca" in url and "signin" not in url and "sign-in" not in url:
        try:
            body = page.evaluate("() => document.body.innerText")
            if any(s in body for s in ["Account Overview", "View Your Bill", "Billing & Payment"]):
                return True
        except Exception:
            pass
    return False


# ---------------------------------------------------------------------------
# Sign in  (SSO — no form; wait for session/redirect to complete)
# ---------------------------------------------------------------------------

OVERVIEW_URL = "https://www.fido.ca/self-serve/overview"


def sign_in(page):
    # Fast path: navigate to the overview page (no account-picker modal).
    # If a valid session cookie exists the page stays on self-serve.
    print("  -> Checking Fido session...")
    try:
        page.goto(OVERVIEW_URL, wait_until="domcontentloaded", timeout=20000)
        time.sleep(3)
        if _is_logged_in(page):
            print("  OK  Already signed in (active session)")
            return
    except Exception:
        pass

    # Session expired — go to sign-in URL and wait for SSO redirect (up to 20 s)
    print("  -> Navigating to Fido sign-in...")
    page.goto(SIGN_IN_URL, wait_until="domcontentloaded", timeout=20000)

    deadline = time.time() + 20
    while time.time() < deadline:
        time.sleep(1)
        try:
            if _is_logged_in(page):
                print("  OK  Signed in via SSO")
                return
        except Exception:
            pass  # page might be mid-navigation

    # Still not logged in — wait up to 5 min for manual login in the browser
    print("  !! Fido login page is open in the browser.")
    print("  Please sign in there.  Waiting up to 5 minutes...")
    deadline = time.time() + 300
    while time.time() < deadline:
        time.sleep(2)
        try:
            if _is_logged_in(page):
                print("  OK  Signed in")
                return
        except Exception:
            pass
    raise RuntimeError("Timed out waiting for Fido login")


# ---------------------------------------------------------------------------
# Navigate to View Bill page + handle account picker
# ---------------------------------------------------------------------------

def go_to_view_bill(page):
    print("  -> Navigating to View Bill...")
    page.goto(VIEW_BILL_URL, wait_until="domcontentloaded", timeout=20000)
    time.sleep(6)
    _select_account(page)
    print(f"  OK  View Bill loaded ({page.url})")


def _select_account(page):
    """If the account selection modal appears, pick FIDO_ACCOUNT_NUMBER."""
    try:
        body = page.evaluate("() => document.body.innerText")
    except Exception:
        return
    if "Select the account" not in body:
        return

    print(f"  -> Account picker detected — selecting {FIDO_ACCOUNT_NUMBER}...")

    # The picker is an Angular card/radio component.  Try several strategies to
    # activate the card before clicking Continue.
    selectors_to_try = [
        f":has-text('{FIDO_ACCOUNT_NUMBER}') >> input[type=radio]:",  # radio inside card
        f"label:has-text('{FIDO_ACCOUNT_NUMBER}')",                    # label wrapping radio
        f"[class*='account']:has-text('{FIDO_ACCOUNT_NUMBER}')",       # any account card
        f"div:has-text('{FIDO_ACCOUNT_NUMBER}') >> nth=0",             # outermost div with number
    ]
    clicked = False
    for sel in selectors_to_try:
        try:
            el = page.locator(sel).first
            el.wait_for(state="visible", timeout=3000)
            el.click(force=True)   # force bypasses Angular pointer-events guards
            clicked = True
            break
        except Exception:
            continue

    if not clicked:
        # Last resort: click the raw text node
        try:
            page.locator(f"text={FIDO_ACCOUNT_NUMBER}").first.click()
        except Exception:
            pass

    # Give Angular time to update the model and enable the Continue button
    time.sleep(2)

    # Click Continue
    _click_first(page, [
        "button:has-text('Continue')",
        "[class*='btn']:has-text('Continue')",
        "a:has-text('Continue')",
    ], timeout=6000)

    page.wait_for_load_state("domcontentloaded", timeout=15000)
    time.sleep(6)


# ---------------------------------------------------------------------------
# Read bill content from the viewInvoiceDetail iframe
# ---------------------------------------------------------------------------

def _get_bill_frame(page, timeout=10):
    deadline = time.time() + timeout
    while time.time() < deadline:
        for frame in page.frames:
            if "viewInvoiceDetail" in frame.url:
                return frame
        time.sleep(0.5)
    return None


# ---------------------------------------------------------------------------
# Parse bill text → structured dict
# ---------------------------------------------------------------------------

_SKIP_RE = re.compile(
    r"^(review this month|view more|view your fido|view message details|"
    r"\(?\*?credits include|any payments we receive|visit our support|"
    r"- opens in new|please scroll down|account messages|"
    r"important fido|read more\.{0,3}|view details|"
    r"thank you for pre-authoriz|your bill is higher|bill cycle end date)",
    re.IGNORECASE,
)

_MOBILE_RE = re.compile(r"^Mobile(.+?(\d{3}[-. ]?\d{3}[-. ]?\d{4}))$")


def _is_amount(s):
    return bool(re.match(r"^-?\$[\d,]+\.\d{2}$", s))


def _to_float(s):
    return float(re.sub(r"[$,]", "", s))


def _parse_bill_text(text):
    """
    Parse the bill iframe innerText into structured data.
    Returns:
    {
      subscribers: [{ name, phone, plan, charges:[{description,amount,type}],
                      hst, subtotal }],
      grand_total: float,
      grand_total_hst: float,
      previous_balance: float,
    }
    """
    raw_lines = [l.strip() for l in text.split("\n") if l.strip()]

    # 1. Locate Mobile header lines, Total label, Previous balance label
    sub_indices = []
    total_idx = None
    prev_bal_idx = None

    for i, line in enumerate(raw_lines):
        if line == "Total":
            total_idx = i
        elif line == "Previous balance":
            prev_bal_idx = i
        elif _MOBILE_RE.match(line):
            sub_indices.append(i)

    # 2. Determine section end boundaries
    section_bounds = []
    for k, start in enumerate(sub_indices):
        end = sub_indices[k + 1] if k + 1 < len(sub_indices) else (
            total_idx if total_idx is not None else len(raw_lines)
        )
        section_bounds.append((start, end))

    # 3. Parse a section's lines into charges + subtotal
    def _parse_section(start_i, end_i):
        charges = []
        hst_total = 0.0
        subtotal = None
        plan = None

        sec = [l for l in raw_lines[start_i:end_i] if not _SKIP_RE.match(l)]
        desc_parts = []
        pending_type = None

        def flush(amt_str):
            nonlocal pending_type
            amt = _to_float(amt_str)
            desc = " ".join(desc_parts).strip()
            ctype = pending_type or ("credit" if amt < 0 else "debit")
            if desc:
                charges.append({"description": desc, "amount": amt, "type": ctype})
            desc_parts.clear()
            pending_type = None

        i = 0
        while i < len(sec):
            line = sec[i]

            # Subtotal
            if line == "Subtotal":
                j = i + 1
                while j < len(sec) and sec[j] in ("debit", "credit"):
                    j += 1
                if j < len(sec) and _is_amount(sec[j]):
                    subtotal = _to_float(sec[j])
                    i = j + 1
                    desc_parts.clear()
                    pending_type = None
                    continue
                i += 1
                continue

            # Inline HST
            hst_m = re.match(r"^(HST[^:]+):\s*(-?\$[\d,]+\.\d{2})$", line)
            if hst_m:
                amt = _to_float(hst_m.group(2))
                hst_total += amt
                charges.append({"description": line, "amount": amt,
                                 "type": "credit" if amt < 0 else "debit"})
                desc_parts.clear()
                pending_type = None
                i += 1
                continue

            # Skip "Total charges/credits before tax"
            if re.match(r"^Total charges/credits", line, re.IGNORECASE):
                i += 1
                continue

            # Type indicator
            if line in ("debit", "credit"):
                pending_type = line
                i += 1
                continue

            # Amount
            if _is_amount(line):
                flush(line)
                i += 1
                continue

            # Plan: "Monthly charges" label — next non-type line is plan name
            if re.match(r"^Monthly charges$", line, re.IGNORECASE):
                desc_parts.append(line)
                if (i + 1 < len(sec)
                        and sec[i + 1] not in ("debit", "credit")
                        and not _is_amount(sec[i + 1])):
                    if not plan:
                        plan = sec[i + 1]
                    desc_parts.append(sec[i + 1])
                    i += 2
                    continue
                i += 1
                continue

            # Description line
            desc_parts.append(line)
            i += 1

        return {"charges": charges, "hst": hst_total, "subtotal": subtotal, "plan": plan}

    # 4. Grand total
    grand_total = None
    grand_total_hst = None
    if total_idx is not None:
        j = total_idx + 1
        while j < len(raw_lines) and raw_lines[j] in ("debit", "credit"):
            j += 1
        if j < len(raw_lines) and _is_amount(raw_lines[j]):
            grand_total = _to_float(raw_lines[j])
        if j + 1 < len(raw_lines):
            hm = re.search(r"\$([\d,]+\.\d{2})\s*HST", raw_lines[j + 1])
            if hm:
                grand_total_hst = float(hm.group(1).replace(",", ""))

    # 5. Previous balance
    previous_balance = 0.0
    if prev_bal_idx is not None:
        end_of_prev = sub_indices[0] if sub_indices else len(raw_lines)
        for i in range(prev_bal_idx, end_of_prev):
            if raw_lines[i] == "Subtotal":
                j = i + 1
                while j < len(raw_lines) and raw_lines[j] in ("debit", "credit"):
                    j += 1
                if j < len(raw_lines) and _is_amount(raw_lines[j]):
                    previous_balance = _to_float(raw_lines[j])
                break

    # 6. Build subscriber list
    subscribers = []
    for (start, end), idx in zip(section_bounds, sub_indices):
        m = _MOBILE_RE.match(raw_lines[idx])
        phone = m.group(2)
        name  = m.group(1).replace(phone, "").strip()
        # Pass start+1 to skip the "MobileName Phone" header line
        parsed = _parse_section(start + 1, end)
        subscribers.append({
            "name":     name,
            "phone":    phone,
            "plan":     parsed["plan"],
            "charges":  parsed["charges"],
            "hst":      round(parsed["hst"], 2),
            "subtotal": parsed["subtotal"],
        })

    return {
        "subscribers":      subscribers,
        "grand_total":      grand_total,
        "grand_total_hst":  grand_total_hst,
        "previous_balance": previous_balance,
    }


# ---------------------------------------------------------------------------
# Extract all billing periods from the Digital Bill dropdown
# ---------------------------------------------------------------------------

def extract_all_periods(page):
    print("  -> Finding Digital Bill select...")
    bill_select = page.locator("select[aria-label='Select Bill']").first
    try:
        bill_select.wait_for(state="visible", timeout=8000)
    except Exception:
        print("  !   Digital Bill select not found")
        return []

    opts = bill_select.locator("option").all()
    period_labels = [o.inner_text().strip() for o in opts]
    print(f"  -> Found {len(period_labels)} billing periods")

    periods = []
    prev_iframe_url = ""

    for idx, label in enumerate(period_labels):
        print(f"  -> Period {idx + 1}/{len(period_labels)}: {label}...", flush=True)

        bill_select.select_option(index=idx)

        # Wait for iframe URL to change
        deadline = time.time() + 12
        while time.time() < deadline:
            frame = _get_bill_frame(page, timeout=1)
            if frame and frame.url != prev_iframe_url:
                break
            time.sleep(0.5)
        time.sleep(3)

        frame = _get_bill_frame(page, timeout=5)
        if not frame:
            print(f"     No iframe for period {label}")
            continue

        prev_iframe_url = frame.url

        # Poll until the frame has fully loaded with bill content
        bill_text = None
        poll_deadline = time.time() + 20
        while time.time() < poll_deadline:
            try:
                frame = _get_bill_frame(page, timeout=1)
                if frame:
                    text = frame.evaluate(
                        "() => document.body ? document.body.innerText : null"
                    )
                    if text and "Mobile" in text and len(text) > 200:
                        bill_text = text
                        break
            except Exception:
                pass
            time.sleep(0.5)

        if not bill_text:
            print(f"     Could not read iframe content for period {label}")
            # Still record the period with the label-parsed total
            amt_m = re.match(r"^\s*\$?([\d,]+\.\d{2})\s*[-\u2013]\s*(.+)$", label)
            period_total = float(amt_m.group(1).replace(",", "")) if amt_m else None
            period_date  = amt_m.group(2).strip() if amt_m else label
            periods.append({
                "period_label":    label.strip(),
                "period_date":     period_date,
                "period_total":    period_total,
                "subscribers":     [],
                "grand_total":     period_total,
                "grand_total_hst": None,
                "previous_balance": 0.0,
            })
            continue

        parsed = _parse_bill_text(bill_text)

        # Parse amount + date from label "$163.63 - February 28, 2026"
        amt_m = re.match(r"^\s*\$?([\d,]+\.\d{2})\s*[-\u2013]\s*(.+)$", label)
        period_total = float(amt_m.group(1).replace(",", "")) if amt_m else parsed.get("grand_total")
        period_date  = amt_m.group(2).strip() if amt_m else label

        # grand_total from the parsed iframe; fall back to the label amount
        grand_total = parsed.get("grand_total") or period_total

        periods.append({
            "period_label":    label.strip(),
            "period_date":     period_date,
            "period_total":    period_total,
            **parsed,
            "grand_total":     grand_total,
        })

    return periods


# ---------------------------------------------------------------------------
# Main — accepts a shared browser context
# ---------------------------------------------------------------------------

def run(context):
    """Scrape Fido billing into fido_data.json using an existing browser context."""
    print("\n" + "=" * 50)
    print("  Fido Billing Scraper")
    print("=" * 50)

    page = context.new_page()
    sign_in(page)
    go_to_view_bill(page)

    periods = extract_all_periods(page)
    current = periods[0] if periods else {}

    data = {
        "account_number": FIDO_ACCOUNT_NUMBER,
        "current_bill":   current,
        "periods":        periods,
        "scraped_at":     datetime.now().isoformat(),
    }
    FIDO_DATA_FILE.write_text(json.dumps(data, indent=2))
    subs = len(current.get("subscribers", []))
    print(f"\n  OK  Saved {len(periods)} periods, {subs} subscriber(s) to {FIDO_DATA_FILE.name}")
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
