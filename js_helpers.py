# JS snippets evaluated in-page via page.evaluate() / page.wait_for_function().
# Using JS polling avoids blocking Playwright locator waits on invisible elements.

AGREE_READY = "() => !!document.querySelector('#cot-terms-agree')"

OK_VISIBLE = (
    "() => Array.from(document.querySelectorAll('button'))"
    ".some(b => b.innerText.trim().toLowerCase() === 'ok' && b.offsetParent !== null)"
)

CLICK_OK = (
    "() => {"
    "  const b = Array.from(document.querySelectorAll('button'))"
    "    .find(b => b.innerText.trim().toLowerCase() === 'ok' && b.offsetParent !== null);"
    "  if (b) { b.click(); return true; } return false;"
    "}"
)

# Property tax form
TAX_FORM_READY = "() => !!document.querySelector('#ROLL_NUMBER')"

TAX_RESULTS_DONE = (
    "() => {"
    "  const main = document.querySelector('#main, main');"
    "  if (!main) return false;"
    "  const t = main.innerText || '';"
    "  return t.includes('ccount')"
    "      || !!document.querySelector('table')"
    "      || t.includes('No records') || t.includes('not found');"
    "}"
)

# Utility form
UTIL_FORM_READY = "() => !!document.querySelector('#accountnum')"

UTIL_RESULTS_DONE = (
    "() => {"
    "  const main = document.querySelector('#main, main');"
    "  if (!main) return false;"
    "  const t = main.innerText || '';"
    "  return t.includes('Account') || !!document.querySelector('table')"
    "      || t.includes('No records') || t.includes('not found');"
    "}"
)
