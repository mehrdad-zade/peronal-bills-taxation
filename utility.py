import js_helpers as js
from config import TORONTO_UTILITY_URL, MAX_RETRIES


def _fill_and_submit(page, util):
    """Fill all utility form fields and submit."""
    page.wait_for_selector("#accountnum", timeout=12000)

    page.locator("#accountnum").fill(util["account_number"])
    print(f"  OK  Account:  {util['account_number']}")

    page.locator("#clientnum").fill(util["client_number"])
    print(f"  OK  Client:   {util['client_number']}")

    page.locator("#lastname").fill(util["last_name"])
    print(f"  OK  Name:     {util['last_name']}")

    page.locator("#postalcode").fill(util["postal_code"])
    print(f"  OK  Postal:   {util['postal_code']}")

    page.locator("#paymentmethod").select_option(label=util["payment_method"].title())
    print(f"  OK  Payment:  {util['payment_method']}")

    page.locator("button:has-text('View Utility Account Details')").click()
    print("  OK  Submitted")


def process_utility(context, util):
    """Open a new tab, complete the utility account lookup, and return the settled page."""
    print(f"\n{'=' * 50}")
    print(f"  {util['label']}")
    print(f"{'=' * 50}")

    for attempt in range(1, MAX_RETRIES + 1):
        page = context.new_page()
        try:
            print(f"  -> Loading (attempt {attempt}/{MAX_RETRIES})...")
            page.goto(TORONTO_UTILITY_URL, wait_until="domcontentloaded")

            # Wait for either the Agree button or the form (shared session skips terms)
            page.wait_for_function(
                f"() => ({js.AGREE_READY})() || ({js.UTIL_FORM_READY})()",
                timeout=12000,
            )
            if page.evaluate(js.AGREE_READY):
                # Agree triggers a full page navigation to the form URL
                page.click("#cot-terms-agree")
                page.wait_for_load_state("domcontentloaded", timeout=15000)
                print("  OK  Agreed to terms")
            else:
                print("  OK  Terms skipped (shared session)")

            page.wait_for_function(
                f"() => ({js.UTIL_FORM_READY})() || ({js.OK_VISIBLE})()",
                timeout=15000,
            )

            if page.evaluate(js.OK_VISIBLE):
                print("  !   Error dialog after load — clicking OK...")
                page.evaluate(js.CLICK_OK)
                page.wait_for_function(js.UTIL_FORM_READY, timeout=10000)
                print("  OK  Form ready after dismissal")

            _fill_and_submit(page, util)

            page.wait_for_function(
                f"() => ({js.UTIL_RESULTS_DONE})() || ({js.OK_VISIBLE})()",
                timeout=25000,
            )

            if page.evaluate(js.OK_VISIBLE):
                print("  !   Error after submit — clicking OK and re-submitting...")
                page.evaluate(js.CLICK_OK)
                page.wait_for_function(js.UTIL_FORM_READY, timeout=10000)
                _fill_and_submit(page, util)
                page.wait_for_function(js.UTIL_RESULTS_DONE, timeout=25000)

            try:
                page.wait_for_load_state("networkidle", timeout=20000)
            except Exception:
                page.wait_for_load_state("domcontentloaded", timeout=10000)

            print(f"  OK  Done — {page.title()}")
            return page

        except Exception as e:
            print(f"  !   Attempt {attempt} failed: {e}")
            try:
                page.close()
            except Exception:
                pass

    raise RuntimeError(f"Failed after {MAX_RETRIES} attempts: {util['label']}")
