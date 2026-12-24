# LeadForge — free B2B lead generation with Google Sheets sync

A self-hosted lead engine with a professional GUI. Pick a **city** from the worldwide
city dropdown and a **business category** from the dropdown (37 categories + "Other" for
any custom keyword), press **Generate leads**, and the app pulls real, verifiable business
listings, scores them for quality, and queues the qualified ones for your Google Sheet.

**Cost: zero.** No API keys, no paid credits, no scraping of directories. Data comes from
OpenStreetMap through the free Overpass and Photon endpoints.

---

## 1. Run it

```bash
cd leadforge
pip install -r requirements.txt
python3 app.py
# → http://localhost:8000
```

The app binds to `0.0.0.0:8000` so it also works behind a preview proxy or on your LAN.

## 2. Use it

1. **City** — type any city worldwide and pick from the live suggestions
   (or click a quick-pick chip: Multan, Lahore, Karachi…).
2. **Business category** — 37 ready categories grouped by industry
   (Food, Retail, Professional Services, Health, Education, Automotive, Industry…)
   plus **"Other — type my own keyword"** for anything niche (e.g. *marble factory*).
3. **Radius** and **max leads**, then **Generate leads**.
4. Filter the table, open any row for the full lead card, copy phone numbers, or export CSV.
5. Everything qualified goes into the **sync queue** → say *"push to Google Sheets"* and the
   rows are appended to your master sheet.

## 3. What "qualified" means

Every listing is scored **0–100**:

| Signal | Points |
|---|---|
| Phone number | +30 (+5 for a second number) |
| Website | +22 |
| Email | +10 |
| Street + building number | +12 |
| Opening hours | +6 |
| Social profile | +4 |
| Verified brand / Wikidata | +3 |
| Postcode, coordinates, city match | +3 / +4 / +2 |

* **Qualified = YES** when the business has a **phone number or a website**.
* **Grade:** A+ ≥ 85 · A 70–84 · B 55–69 · C 40–54 · D < 40
* **Priority:** High ≥ 70 · Medium 50–69 · Low < 50

## 4. The Google Sheet

**LeadForge — Business Lead Master List**
https://docs.google.com/spreadsheets/d/1cPsYooBHydi7-mm66Mdll1TcOZU34lzDdNhMbJ2Nogw/edit

| Tab | What it holds |
|---|---|
| **Leads** | One row per qualified lead, 23 columns: Lead ID, Business Name, Business Type, Phone, Website, Email, Full Address, Area, City, Country, Latitude, Longitude, Opening Hours, Quality Score, Grade, Qualified, Priority, Status, Owner, Source, Source Link, Date Added, Notes. Frozen header + frozen ID/name columns, zebra banding, autofilter, colour scale on Quality Score, A+ highlight, and a **Status dropdown** (New → Contacted → Interested → Qualified → Not Interested → Won → Lost). |
| **Dashboard** | Live formulas: totals, qualified count, average score, A-tier count, phone/website coverage, cities covered, a sales-status funnel and dynamic business-type + city breakdowns. |
| **Read Me** | How the scoring works and how to work the list. |

Every row carries a **Source Link** to its exact OpenStreetMap record, so any lead can be
verified in one click.

## 5. Architecture

```
leadforge/
├── app.py            Flask server + REST API + sync queue (storage/pending_leads.json)
├── engine.py         Geocoding, Overpass queries, normalisation, lead scoring, cache
├── categories.py     37 business categories → OSM tag filters, popular cities
├── templates/index.html
├── static/style.css  Dark professional dashboard styling
├── static/app.js     City autocomplete, table, filters, CSV export, lead drawer
└── storage/          Lead queue, JSON snapshots of each run, 12-hour result cache
```

**API**

| Route | Purpose |
|---|---|
| `GET /api/cities?q=` | Worldwide city suggestions |
| `POST /api/search` | `{city_query, category, keyword, radius_km, limit}` → scored leads |
| `GET /api/queue` | Qualified leads waiting for the sheet |
| `POST /api/queue/mark-synced` | Mark rows as written |
| `GET /api/export.csv?scope=last\|queue` | CSV export |

## 6. Notes and limits

* **Contact density varies by city.** OpenStreetMap is excellent in Europe/North America and
  thinner in Pakistan (roughly 5–10% of Pakistani listings carry a phone). The app therefore
  scans every business in the area and returns the *most contactable* ones first, and shows the
  local contact-coverage percentage so you always know what the data can support.
* Public Overpass mirrors get busy at peak times; the app walks four mirrors with a retry
  budget, and caches every result for 12 hours, so repeat runs are instant.
* Contact details are community-maintained. Confirm a number or website before pitching.
* Data © OpenStreetMap contributors, licensed **ODbL 1.0** — free to use commercially with
  attribution, which the sheet and the UI both carry.
