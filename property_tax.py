import js_helpers as js
from config import TORONTO_TAX_URL, MAX_RETRIES


def _accept_terms(page):
    """Click Agree if shown; skip silently if the form is already visible (shared session)."""
    page.wait_for_function(
        f"() => ({js.AGREE_READY})() || ({js.TAX_FORM_READY})()",
        timeout=12000,
    )
    if page.evaluate(js.AGREE_READY):
        page.evaluate("document.querySelector('#cot-terms-agree').click()")
        print("  OK  Agreed to terms")
    else:
        print("  OK  Terms skipped (shared session)")


def _fill_and_submit(page, prop):
    """Fill all four required fields and click submit."""
    page.wait_for_selector("#ROLL_NUMBER", timeout=10000)
    page.locator("#ROLL_NUMBER").fill(prop["assessment_roll"])
    page.locator("#LAST_NAME").fill(prop["last_name"])
    page.locator("#POSTAL_CODE").fill(prop["postal_code"])
    page.locator("#CUSTOMER_NUMBER").fill(prop["customer_number"])
    print(f"  OK  Roll:     {prop['assessment_roll']}")
    print(f"  OK  Name:     {prop['last_name']}")
    print(f"  OK  Postal:   {prop['postal_code']}")
    print(f"  OK  Customer: {prop['customer_number']}")
    page.locator("button:has-text('View property tax details')").click()
    print("  OK  Submitted")


def _dismiss_error_and_wait(page, form_js):
    """If an error dialog is visible, click OK and wait for the form to reappear."""
    if page.evaluate(js.OK_VISIBLE):
        print("  !   Error dialog — clicking OK...")
        page.evaluate(js.CLICK_OK)
        page.wait_for_function(form_js, timeout=10000)
        print("  OK  Form ready after dismissal")


def process_property(context, prop):
    """Open a new tab, complete the property tax lookup, and return the settled page."""
    print(f"\n{'=' * 50}")
    print(f"  {prop['label']}")
    print(f"{'=' * 50}")

    for attempt in range(1, MAX_RETRIES + 1):
        page = context.new_page()
        try:
            print(f"  -> Loading (attempt {attempt}/{MAX_RETRIES})...")
            page.goto(TORONTO_TAX_URL, wait_until="domcontentloaded")
            _accept_terms(page)

            page.wait_for_function(
                f"() => ({js.TAX_FORM_READY})() || ({js.OK_VISIBLE})()",
                timeout=15000,
            )
            _dismiss_error_and_wait(page, js.TAX_FORM_READY)

            _fill_and_submit(page, prop)

            page.wait_for_function(
                f"() => ({js.TAX_RESULTS_DONE})() || ({js.OK_VISIBLE})()",
                timeout=25000,
            )

            if page.evaluate(js.OK_VISIBLE):
                print("  !   Error after submit — clicking OK and re-submitting...")
                page.evaluate(js.CLICK_OK)
                page.wait_for_function(js.TAX_FORM_READY, timeout=10000)
                _fill_and_submit(page, prop)
                page.wait_for_function(js.TAX_RESULTS_DONE, timeout=25000)

            # Click through to the property details link in the results list
            keywords = [
                w for w in prop["label"].split("-")[-1].strip().split() if len(w) > 3
            ]
            for kw in keywords + ["View account", "View details"]:
                try:
                    lnk = page.get_by_text(kw, exact=False).first
                    if lnk.is_visible():
                        lnk.click()
                        print(f"  OK  Clicked result: {kw}")
                        break
                except Exception:
                    continue

            # Wait for the details page to fully settle before moving on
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

    raise RuntimeError(f"Failed after {MAX_RETRIES} attempts: {prop['label']}")
