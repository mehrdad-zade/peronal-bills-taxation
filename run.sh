#!/usr/bin/env bash

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if [ ! -d ".venv" ]; then
  echo "Creating environment..."
  python3 -m venv .venv
  source .venv/bin/activate
  pip install --quiet playwright python-dotenv flask
  playwright install chromium
else
  source .venv/bin/activate
  python3 -c "import flask" 2>/dev/null || pip install --quiet flask
fi

# ── Kill any existing process on port 5000 first ─────────────────────────
lsof -ti tcp:5000 | xargs kill -9 2>/dev/null || true
sleep 1

# ── Start Flask dashboard in background ───────────────────────────────────
echo ""
echo "  Starting billing dashboard server (http://127.0.0.1:5000)..."
python3 app.py &
FLASK_PID=$!
sleep 2  # Give Flask time to bind

# ── All tabs: Rogers → Property Tax → Utility → Dashboard ─────────────────
echo ""
echo "══════════════════════════════════════"
echo "  Launching Chrome with all tabs"
echo "══════════════════════════════════════"
python3 -u lookup.py

# Keep Flask alive until Ctrl+C
echo ""
echo "  Dashboard running at http://127.0.0.1:5000 — press Ctrl+C to stop."
wait $FLASK_PID


