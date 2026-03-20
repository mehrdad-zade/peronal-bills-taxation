# Personal Bills Tracker

A local dashboard that automates fetching and displaying recurring household bills in a single browser window. It scrapes Rogers and Fido billing history, opens Toronto property tax and utility account lookup pages, and serves everything through a small Flask dashboard.

## What it does

- **Rogers** — logs in, handles 2FA, and scrapes the full payment history table into `rogers_data.json`
- **Fido** — logs in via SSO, selects the configured account, reads each billing period from the digital bill iframe, and saves structured data to `fido_data.json`
- **Toronto Property Tax** — opens the city's property tax lookup portal and pre-fills your property details for each configured property
- **Toronto Utility Account** — opens the utility account lookup portal and pre-fills your account details
- **Dashboard** — a Flask web app served at `http://localhost:5000` that displays all the above data in one place

Everything runs inside a single Chrome window via Playwright's remote debugging protocol, so you can interact with 2FA prompts directly in the browser.

## Requirements

- Python 3.11+
- Google Chrome installed at the default macOS path (`/Applications/Google Chrome.app`)

## Setup

```bash
# 1. Clone the repo
git clone <repo-url>
cd personal-bills-tracker

# 2. Copy the environment template and fill in your values
cp .env.example .env
# Edit .env with your credentials and account details

# 3. Run (creates .venv automatically on first run)
./run.sh
```

`run.sh` will:
1. Create a `.venv` and install dependencies (`playwright`, `python-dotenv`, `flask`) on the first run
2. Start the Flask dashboard in the background
3. Launch Chrome with remote debugging enabled
4. Open all tabs: Rogers → Fido → Property Tax (×2) → Utility → Dashboard

## Configuration

All sensitive values are kept in `.env` (never committed). Copy `.env.example` to get started:

| Variable | Description |
|---|---|
| `PROPERTY1_LABEL` / `PROPERTY2_LABEL` | Display name for each property in the dashboard |
| `PROPERTY1_LAST_NAME` etc. | Last name used on the Toronto tax lookup form |
| `PROPERTY1_ASSESSMENT_ROLL` | 21-digit assessment roll number (dashes optional) |
| `PROPERTY1_CUSTOMER_NUMBER` | Toronto tax customer number |
| `PROPERTY1_POSTAL_CODE` | Property postal code |
| `UTILITY_ACCOUNT_NUMBER` etc. | Toronto utility account credentials |
| `ROGERS_EMAIL` / `ROGERS_PASSWORD` | Rogers MyRogers login |
| `FIDO_EMAIL` / `FIDO_PASSWORD` | Fido self-serve login |
| `FIDO_ACCOUNT_NUMBER` | Fido mobile account number (for account picker) |
| `x_MONTHLY_PAYMENT`, `x_INTEREST`, `x_RATE` | Mortgage 1 figures |
| `y_MONTHLY_PAYMENT`, `y_INTEREST`, `y_RATE`, `y_MAINTENANCE_FEE` | Mortgage 2 figures |

## Project structure

```
app.py            Flask API server and dashboard entry point
lookup.py         Main orchestrator — runs all scrapers and opens all tabs
rogers.py         Rogers billing scraper (Playwright)
fido.py           Fido billing scraper (Playwright)
property_tax.py   Toronto property tax tab automation
utility.py        Toronto utility account tab automation
browser.py        Chrome launcher and Playwright CDP connection helper
config.py         Reads all settings from environment variables
js_helpers.py     Reusable JS snippets evaluated in-page
run.sh            One-command launcher (sets up venv, starts Flask, runs lookup)
templates/
  index.html      Dashboard UI
.env.example      Environment variable template (safe to commit)
rogers_data.json  Scraped Rogers data (auto-generated, gitignored if sensitive)
fido_data.json    Scraped Fido data (auto-generated, gitignored if sensitive)
```

## Notes

- The scraper opens a real Chrome window. If Rogers or Fido require 2FA, complete it in the browser — the script will wait up to 5 minutes.
- Run `./run.sh` again any time to refresh all data.
- The Flask server stays running after the scraper finishes so you can keep the dashboard open. Press `Ctrl+C` to stop it.
