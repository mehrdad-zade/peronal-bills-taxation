"""Flask server for the Bills Dashboard."""

import json
from pathlib import Path

from flask import Flask, jsonify, render_template

from config import MORTGAGES, ROGERS_DATA_FILE, FIDO_DATA_FILE

app = Flask(__name__)
app.config["TEMPLATES_AUTO_RELOAD"] = True
DATA_FILE = ROGERS_DATA_FILE


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/bills")
def bills_api():
    if not DATA_FILE.exists():
        return jsonify({"bills": [], "error": "No data yet. Run rogers.py first."})
    return jsonify(json.loads(DATA_FILE.read_text()))


@app.route("/api/fido")
def fido_api():
    if not FIDO_DATA_FILE.exists():
        return jsonify({"account_number": None, "current_bill": {}, "periods": [],
                        "error": "No Fido data yet. Run fido.py first."})
    return jsonify(json.loads(FIDO_DATA_FILE.read_text()))


@app.route("/api/mortgages")
def mortgages_api():
    return jsonify(MORTGAGES)


if __name__ == "__main__":
    print("\nRogers Billing Dashboard → http://localhost:5000")
    print("Press Ctrl+C to stop.\n")
    app.run(debug=False, host="127.0.0.1", port=5000, use_reloader=False)
