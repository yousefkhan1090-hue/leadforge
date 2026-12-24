"""
LeadForge — free, professional lead generation app.

Run:  python3 app.py    ->  http://0.0.0.0:8000

Leads come from OpenStreetMap's official open data (ODbL) via the free
Overpass + Photon APIs. No paid credits, no API keys, no scraping.
Qualified leads are queued locally and pushed into your Google Sheet.
"""

from __future__ import annotations

import csv
import io
import json
import os
import threading
import time

from flask import Flask, Response, jsonify, render_template, request

import engine
from categories import CATEGORIES, CATEGORY_BY_ID, POPULAR_CITIES

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STORE_DIR = os.path.join(BASE_DIR, "storage")
EXPORT_DIR = os.path.join(STORE_DIR, "exports")
PENDING_FILE = os.path.join(STORE_DIR, "pending_leads.json")
def _safe_mkdir(path):
    """Hosts such as some free PaaS run on a read-only FS — never crash over it."""
    try:
        os.makedirs(path, exist_ok=True)
    except OSError:
        pass


_safe_mkdir(EXPORT_DIR)

MASTER_SHEET_URL = "https://docs.google.com/spreadsheets/d/1cPsYooBHydi7-mm66Mdll1TcOZU34lzDdNhMbJ2Nogw/edit"

app = Flask(__name__)
_lock = threading.Lock()
LAST_RESULT: dict = {}

SHEET_COLUMNS = [
    ("lead_id", "Lead ID"),
    ("name", "Business Name"),
    ("category", "Business Type"),
    ("phone", "Phone"),
    ("website", "Website"),
    ("email", "Email"),
    ("address", "Full Address"),
    ("area", "Area / Locality"),
    ("city", "City"),
    ("country", "Country"),
    ("latitude", "Latitude"),
    ("longitude", "Longitude"),
    ("opening_hours", "Opening Hours"),
    ("quality_score", "Quality Score"),
    ("grade", "Grade"),
    ("qualified", "Qualified"),
    ("priority", "Priority"),
    ("status", "Status"),
    ("owner", "Owner / Assigned"),
    ("source", "Source"),
    ("source_url", "Source Link"),
    ("date_added", "Date Added"),
    ("notes", "Notes"),
]


# --------------------------------------------------------------------------
# storage helpers
# --------------------------------------------------------------------------
def _load_store() -> dict:
    if not os.path.exists(PENDING_FILE):
        return {"leads": {}}
    try:
        with open(PENDING_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        data.setdefault("leads", {})
        return data
    except Exception:
        return {"leads": {}}


def _save_store(store: dict) -> None:
    tmp = PENDING_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(store, fh, indent=1, ensure_ascii=False)
    os.replace(tmp, PENDING_FILE)


def _today() -> str:
    return time.strftime("%Y-%m-%d")


def _queue_leads(leads: list[dict]) -> int:
    """Queue freshly found *qualified* leads for the Google Sheet."""
    added = 0
    with _lock:
        store = _load_store()
        for lead in leads:
            if not lead.get("qualified"):
                continue
            lid = lead["lead_id"]
            if lid in store["leads"]:
                continue
            record = dict(lead)
            record["date_added"] = _today()
            record["synced"] = False
            store["leads"][lid] = record
            added += 1
        _save_store(store)
    return added


def _csv_rows(leads: list[dict]) -> list[list]:
    return [[str(l.get(key, "") if l.get(key) is not None else "") for key, _ in SHEET_COLUMNS] for l in leads]


# --------------------------------------------------------------------------
# routes
# --------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template(
        "index.html",
        categories=CATEGORIES,
        popular_cities=POPULAR_CITIES,
        sheet_url=MASTER_SHEET_URL,
    )


@app.route("/api/meta")
def api_meta():
    groups: dict[str, list] = {}
    for cat in CATEGORIES:
        groups.setdefault(cat["group"], []).append({"id": cat["id"], "label": cat["label"]})
    store = _load_store()
    pending = sum(1 for l in store["leads"].values() if not l.get("synced"))
    return jsonify({
        "categories": groups,
        "popular_cities": POPULAR_CITIES,
        "queue": {"pending": pending, "total": len(store["leads"])},
        "columns": [label for _, label in SHEET_COLUMNS],
        "source": "OpenStreetMap contributors — ODbL 1.0",
    })


@app.route("/api/cities")
def api_cities():
    q = request.args.get("q", "")
    try:
        return jsonify({"results": engine.geocode_city(q)})
    except Exception as exc:
        return jsonify({"results": [], "error": str(exc)}), 200


@app.route("/api/search", methods=["POST"])
def api_search():
    payload = request.get_json(silent=True) or {}
    city = payload.get("city") or {}
    category_id = payload.get("category", "all")
    keyword = (payload.get("keyword") or "").strip()
    radius_km = float(payload.get("radius_km") or 10)
    limit = int(payload.get("limit") or 100)

    # resolve the city: either a picked suggestion or a raw typed name
    if not city.get("lat"):
        raw = (payload.get("city_query") or "").strip()
        if not raw:
            return jsonify({"error": "Please choose a city first."}), 400
        candidates = engine.geocode_city(raw, limit=5)
        if not candidates:
            return jsonify({"error": f'City "{raw}" was not found. Try "Multan, Pakistan".'}), 404
        city = candidates[0]

    if category_id == "custom" and not keyword:
        return jsonify({"error": "Type a business keyword for the custom category."}), 400

    try:
        result = engine.run_search(city, category_id, keyword, radius_km, limit)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 502

    new_queued = _queue_leads(result["leads"])
    result["stats"]["new_to_queue"] = new_queued
    result["stats"]["queue_pending"] = sum(1 for l in _load_store()["leads"].values() if not l.get("synced"))

    global LAST_RESULT
    LAST_RESULT = result

    # keep a copy on disk for the importer / audits
    stamp = time.strftime("%Y%m%d-%H%M%S")
    slug = f"{result['meta']['city'].get('name','city')}-{category_id}".lower().replace(" ", "-")
    path = os.path.join(EXPORT_DIR, f"leads-{slug}-{stamp}.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=1, ensure_ascii=False)
    result["saved_to"] = os.path.basename(path)

    return jsonify(result)


@app.route("/api/export.csv")
def api_export():
    scope = request.args.get("scope", "last")
    if scope == "queue":
        leads = [l for l in _load_store()["leads"].values() if not l.get("synced")]
    else:
        leads = LAST_RESULT.get("leads", [])
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([label for _, label in SHEET_COLUMNS])
    writer.writerows(_csv_rows(leads))
    fname = f"leadforge-{scope}-{time.strftime('%Y%m%d-%H%M')}.csv"
    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@app.route("/api/queue")
def api_queue():
    """Everything waiting to be written to the Google Sheet."""
    store = _load_store()
    pending = [l for l in store["leads"].values() if not l.get("synced")]
    pending.sort(key=lambda x: (-x.get("quality_score", 0), x.get("name", "")))
    return jsonify({"pending": pending, "count": len(pending), "total": len(store["leads"])})


@app.route("/api/queue/mark-synced", methods=["POST"])
def api_mark_synced():
    payload = request.get_json(silent=True) or {}
    ids = payload.get("ids")
    with _lock:
        store = _load_store()
        marked = 0
        for lid, lead in store["leads"].items():
            if (ids is None or lid in ids) and not lead.get("synced"):
                lead["synced"] = True
                lead["synced_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
                marked += 1
        _save_store(store)
    return jsonify({"marked": marked, "pending": sum(1 for l in _load_store()["leads"].values() if not l.get("synced"))})


@app.route("/api/health")
def api_health():
    return jsonify({"ok": True, "time": time.strftime("%Y-%m-%d %H:%M:%S")})


if __name__ == "__main__":
    # Every free host injects its own port: Render/Railway/Fly -> $PORT,
    # Hugging Face Spaces -> 7860, local -> 8000.
    port = int(os.environ.get("PORT", "8000"))
    print(f"LeadForge running on http://0.0.0.0:{port}")
    app.run(host="0.0.0.0", port=port, debug=False, threaded=True)
