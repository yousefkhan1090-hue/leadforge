"""
LeadForge engine
================
Free, key-less lead generation on top of OpenStreetMap's official open data:

  * Photon / Nominatim (OpenStreetMap)  -> city geocoding, worldwide
  * Overpass API (OpenStreetMap)        -> official business listings with
                                          names, phones, websites, addresses
  * Local scoring engine                -> lead qualification (0-100 + grade)

Data licence: OpenStreetMap contributors, ODbL 1.0.
"""

from __future__ import annotations

import concurrent.futures
import hashlib
import json
import math
import os
import re
import time
import unicodedata

import requests

from categories import CATEGORY_BY_ID

UA = "LeadForge/1.0 (free lead generation app; contact: user)"

# Ordered by how reliably each public mirror answered during testing.
OVERPASS_ENDPOINTS = [
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]

_geocode_cache: dict[str, tuple[float, list[dict]]] = {}
_last_geocode_at = 0.0

CACHE_DIR = os.environ.get("CACHE_DIR") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "storage", "cache"
)
try:
    os.makedirs(CACHE_DIR, exist_ok=True)
except OSError:
    pass
CACHE_TTL_SECONDS = 12 * 3600
try:
    os.makedirs(CACHE_DIR, exist_ok=True)
except OSError:
    pass

# Things that carry an OSM business tag but are not sales leads.
NOISE = {
    "office": {"political_party", "government", "ngo", "diplomatic", "association",
               "religion", "political", "administrative", "research", "charity",
               "foundation", "union", "coworking"},
    "amenity": {"place_of_worship", "parking", "bench", "waste_basket", "toilets",
                "drinking_water", "atm", "bicycle_parking", "shelter", "fountain",
                "clock", "recycling", "bus_station", "taxi", "post_box", "telephone",
                "vending_machine", "fire_station", "police", "townhall", "courthouse",
                "prison", "public_building", "grave_yard", "monastery", "community_centre",
                "social_facility", "watering_place", "bbq"},
    "tourism": {"information", "artwork", "attraction", "viewpoint", "picnic_site",
                "museum", "gallery", "yes"},
    "leisure": {"park", "playground", "pitch", "garden", "nature_reserve", "track",
                "common", "fitness_station", "slipway", "marina", "water_park"},
    "shop": {"vacant", "no", "none", "charity", "money_lender", "pawnbroker"},
    "healthcare": {"yes"},
}


# (osm key, value) -> human business type shown to the user
TYPE_LABELS = {
    ("amenity", "restaurant"): "Restaurant", ("amenity", "cafe"): "Café",
    ("amenity", "fast_food"): "Fast food", ("amenity", "food_court"): "Food court",
    ("amenity", "bank"): "Bank", ("amenity", "bureau_de_change"): "Money exchange",
    ("amenity", "pharmacy"): "Pharmacy", ("amenity", "clinic"): "Clinic",
    ("amenity", "doctors"): "Doctors' practice", ("amenity", "dentist"): "Dental clinic",
    ("amenity", "hospital"): "Hospital", ("amenity", "laboratory"): "Diagnostic lab",
    ("amenity", "school"): "School", ("amenity", "college"): "College",
    ("amenity", "university"): "University", ("amenity", "driving_school"): "Driving school",
    ("amenity", "fuel"): "Fuel station", ("amenity", "marketplace"): "Market",
    ("amenity", "cinema"): "Cinema", ("amenity", "theatre"): "Theatre",
    ("amenity", "events_venue"): "Event venue", ("amenity", "auditorium"): "Marriage hall / auditorium",
    ("amenity", "conference_centre"): "Conference centre", ("amenity", "post_office"): "Post / courier office",
    ("amenity", "car_rental"): "Car rental", ("amenity", "car_wash"): "Car wash",
    ("amenity", "childcare"): "Childcare centre", ("amenity", "library"): "Library",
    ("shop", "car"): "Car dealer", ("shop", "car_repair"): "Car workshop",
    ("shop", "car_parts"): "Spare parts", ("shop", "tyres"): "Tyre shop",
    ("shop", "motorcycle"): "Motorcycle dealer", ("shop", "clothes"): "Clothing store",
    ("shop", "shoes"): "Shoe store", ("shop", "boutique"): "Boutique",
    ("shop", "electronics"): "Electronics store", ("shop", "mobile_phone"): "Mobile phone shop",
    ("shop", "computer"): "Computer shop", ("shop", "supermarket"): "Supermarket",
    ("shop", "convenience"): "Convenience store", ("shop", "grocery"): "Grocery store",
    ("shop", "bakery"): "Bakery", ("shop", "confectionery"): "Sweet shop",
    ("shop", "butcher"): "Butcher", ("shop", "furniture"): "Furniture store",
    ("shop", "hardware"): "Hardware store", ("shop", "doityourself"): "DIY / building store",
    ("shop", "paint"): "Paint store", ("shop", "jewelry"): "Jeweller",
    ("shop", "hairdresser"): "Salon / barber", ("shop", "beauty"): "Beauty salon",
    ("shop", "optician"): "Optician", ("shop", "travel_agency"): "Travel agency",
    ("shop", "mall"): "Shopping mall", ("shop", "department_store"): "Department store",
    ("shop", "books"): "Bookshop", ("shop", "stationery"): "Stationery shop",
    ("shop", "copyshop"): "Print / copy shop", ("shop", "photo"): "Photo studio",
    ("shop", "laundry"): "Laundry", ("shop", "dry_cleaning"): "Dry cleaner",
    ("shop", "tailor"): "Tailor", ("shop", "sports"): "Sports shop",
    ("shop", "yes"): "Retail shop", ("shop", "wholesale"): "Wholesaler",
    ("office", "estate_agent"): "Real estate agent", ("office", "lawyer"): "Law firm",
    ("office", "accountant"): "Accounting firm", ("office", "it"): "IT company",
    ("office", "insurance"): "Insurance agency", ("office", "advertising_agency"): "Advertising agency",
    ("office", "engineer"): "Engineering firm", ("office", "architect"): "Architect",
    ("office", "company"): "Company office", ("office", "logistics"): "Logistics company",
    ("office", "educational_institution"): "Educational institute",
    ("office", "financial"): "Financial services", ("office", "travel_agent"): "Travel agent",
    ("office", "construction_company"): "Construction company", ("office", "telecommunication"): "Telecom company",
    ("tourism", "hotel"): "Hotel", ("tourism", "guest_house"): "Guest house",
    ("tourism", "motel"): "Motel", ("tourism", "hostel"): "Hostel",
    ("tourism", "travel_agency"): "Travel agency",
    ("leisure", "fitness_centre"): "Gym / fitness centre", ("leisure", "sports_centre"): "Sports centre",
    ("leisure", "spa"): "Spa", ("healthcare", "dentist"): "Dental clinic",
    ("healthcare", "laboratory"): "Diagnostic lab", ("man_made", "works"): "Factory",
}

_TYPE_KEYS = ("shop", "amenity", "office", "tourism", "leisure", "craft", "healthcare", "man_made")


def business_type(tags: dict) -> str:
    """Best-effort human label for what this business actually does."""
    for key in _TYPE_KEYS:
        value = str(tags.get(key, "")).strip().lower()
        if not value or value in ("yes", "no"):
            continue
        label = TYPE_LABELS.get((key, value))
        if label:
            return label
        pretty = value.replace("_", " ").title()
        if key == "shop":
            return f"{pretty} store"
        if key == "craft":
            return f"{pretty} (trade)"
        return pretty
    return "Business"


def _is_noise(tags: dict) -> bool:
    for key, blocked in NOISE.items():
        val = str(tags.get(key, "")).strip().lower()
        if val and (val in blocked):
            return True
    # a name that is only an organisation type word
    return False


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept": "application/json"})
    return s


def _clean(value) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def _first(tags: dict, *keys: str) -> str:
    for k in keys:
        v = _clean(tags.get(k))
        if v:
            return v
    return ""


def _phone(tags: dict) -> str:
    """Normalise a phone number into something a sales rep can actually dial."""
    raw = _first(tags, "phone", "contact:phone", "contact:mobile", "mobile", "telephone",
                 "brand:phone", "operator:phone")
    if not raw:
        return ""
    numbers = []
    for part in re.split(r"[;,]", raw):
        part = _clean(part)
        if not part:
            continue
        # strip a leading "tel:" and any spaces/dashes between digits
        part = re.sub(r"^tel:", "", part, flags=re.I)
        digits = re.sub(r"[^\d+]", "", part)
        if len(re.sub(r"\D", "", digits)) >= 7:
            numbers.append(digits)
    return " / ".join(dict.fromkeys(numbers))


def _website(tags: dict) -> str:
    raw = _first(tags, "website", "contact:website", "url", "website:en",
                 "brand:website", "operator:website", "contact:url")
    if not raw:
        fb = _first(tags, "contact:facebook", "facebook")
        if fb:
            raw = fb if fb.startswith("http") else f"https://facebook.com/{fb.lstrip('@/')}"
    if not raw:
        return ""
    # Some listings put a phone number in the website field — do not fake a URL.
    stripped = re.sub(r"[^\w.]", "", raw)
    if not re.search(r"\.[a-zA-Z]{2,}", stripped) or not re.search(r"[a-zA-Z]", stripped):
        return ""
    if not raw.lower().startswith(("http://", "https://")):
        raw = "https://" + raw
    return raw


def _salvage_phone(tags: dict) -> str:
    """If a phone number was typed into the website/contact field, use it."""
    raw = _first(tags, "website", "contact:website", "contact:phone", "phone")
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) >= 9 and len(digits) >= 0.6 * len(re.sub(r"\s", "", raw or "")):
        return raw.strip()
    return ""


def _email(tags: dict) -> str:
    raw = _first(tags, "email", "contact:email", "brand:email", "operator:email")
    return raw if "@" in raw else ""


def _social(tags: dict) -> str:
    parts = []
    for key, base in (("contact:facebook", "facebook.com/"), ("facebook", "facebook.com/"),
                      ("contact:instagram", "instagram.com/"), ("instagram", "instagram.com/")):
        v = _first(tags, key)
        if v and v not in parts:
            parts.append(v if v.startswith("http") else base + v.lstrip("@/"))
    return " | ".join(dict.fromkeys(parts))


def _address(tags: dict, city: str, country: str) -> tuple[str, str]:
    """Return (full_address, area_locality)."""
    hn = _first(tags, "addr:housenumber")
    street = _first(tags, "addr:street")
    area = _first(tags, "addr:suburb", "addr:neighbourhood", "addr:quarter", "addr:district", "addr:city_district")
    full_form = _first(tags, "addr:full", "address")
    postcode = _first(tags, "addr:postcode")

    if full_form:
        return full_form, area or city
    bits = []
    if hn and street:
        bits.append(f"{hn} {street}")
    elif street:
        bits.append(street)
    if area:
        bits.append(area)
    if city:
        bits.append(city)
    if postcode:
        bits.append(postcode)
    if country:
        bits.append(country)
    return ", ".join(bits), area or city


def _is_closed(tags: dict) -> bool:
    for key in tags:
        if key.startswith(("disused:", "abandoned:", "demolished:", "razed:", "was:")):
            return True
    if _clean(tags.get("shop")) == "vacant" or _clean(tags.get("disused")) == "yes":
        return True
    if _clean(tags.get("opening_hours")).lower().startswith("closed"):
        return True
    return False


def _key(name: str) -> str:
    txt = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", txt.lower())


# --------------------------------------------------------------------------
# 1. city geocoding (worldwide)
# --------------------------------------------------------------------------
def geocode_city(query: str, limit: int = 8) -> list[dict]:
    """Resolve a free-text city into lat/lon candidates. Photon first, Nominatim fallback."""
    global _last_geocode_at
    query = _clean(query)
    if len(query) < 2:
        return []
    cache_key = f"{query.lower()}|{limit}"
    if cache_key in _geocode_cache:
        return _geocode_cache[cache_key][1]

    results: list[dict] = []
    s = _session()

    # --- Photon (komoot) : fast, type-ahead friendly ---
    try:
        r = s.get("https://photon.komoot.io/api/", params={"q": query, "limit": limit, "lang": "en"}, timeout=15)
        if r.ok:
            for f in r.json().get("features", []):
                p = f.get("properties", {})
                coords = f.get("geometry", {}).get("coordinates") or [None, None]
                if coords[0] is None:
                    continue
                name = _clean(p.get("name"))
                if not name:
                    continue
                state = _clean(p.get("state") or p.get("county"))
                country = _clean(p.get("country"))
                label_parts = [name]
                if state and state.lower() != name.lower():
                    label_parts.append(state)
                if country:
                    label_parts.append(country)
                results.append({
                    "name": name,
                    "state": state,
                    "country": country,
                    "country_code": _clean(p.get("countrycode")),
                    "lat": float(coords[1]),
                    "lon": float(coords[0]),
                    "display": ", ".join(label_parts),
                    "type": _clean(p.get("type") or p.get("osm_value")),
                })
    except Exception:
        pass

    # --- Nominatim fallback (respecting 1 req/sec policy) ---
    if not results:
        wait = 1.05 - (time.time() - _last_geocode_at)
        if wait > 0:
            time.sleep(wait)
        try:
            r = s.get(
                "https://nominatim.openstreetmap.org/search",
                params={"q": query, "format": "jsonv2", "limit": limit,
                        "addressdetails": 1, "accept-language": "en"},
                timeout=20,
            )
            _last_geocode_at = time.time()
            if r.ok:
                for item in r.json():
                    addr = item.get("address", {})
                    name = _clean(addr.get("city") or addr.get("town") or addr.get("village")
                                  or addr.get("municipality") or item.get("name"))
                    state = _clean(addr.get("state") or addr.get("province"))
                    country = _clean(addr.get("country"))
                    label_parts = [name] if name else []
                    if state and state.lower() != (name or "").lower():
                        label_parts.append(state)
                    if country:
                        label_parts.append(country)
                    results.append({
                        "name": name or _clean(item.get("display_name", "")).split(",")[0],
                        "state": state,
                        "country": country,
                        "country_code": _clean(addr.get("country_code")).upper(),
                        "lat": float(item["lat"]),
                        "lon": float(item["lon"]),
                        "display": ", ".join([p for p in label_parts if p]),
                        "type": _clean(item.get("type")),
                    })
        except Exception:
            pass

    # de-duplicate on rounded coordinates
    seen, out = set(), []
    for item in results:
        k = (round(item["lat"], 2), round(item["lon"], 2), item["name"].lower())
        if k in seen:
            continue
        seen.add(k)
        out.append(item)

    _geocode_cache[cache_key] = (time.time(), out)
    return out


# --------------------------------------------------------------------------
# 2. business listing lookup (Overpass)
# --------------------------------------------------------------------------
def _escape_regex(text: str) -> str:
    return re.sub(r'([\\^$.|?*+()\[\]{}"])', r"\\\1", text)


# amenity values that are infrastructure, not businesses
_NON_BUSINESS_AMENITY = (
    "parking|bench|waste_basket|toilets|drinking_water|atm|bicycle_parking|"
    "shelter|fountain|clock|recycling|bus_station|taxi|charging_station|"
    "place_of_worship|grave_yard|public_building|post_box|telephone|vending_machine"
)

POI_KEYS = ("shop", "amenity", "office", "craft", "tourism", "leisure", "healthcare")


def bbox_for(lat: float, lon: float, radius_km: float) -> str:
    """Square search box around a point (south,west,north,east).

    A bounding-box query is roughly ten times faster on Overpass than an
    `around:` radius query for the same area, which is what makes this app feel
    responsive on free public infrastructure.
    """
    r = max(0.5, min(radius_km, 50))
    dlat = r / 111.0
    dlon = r / (111.0 * max(0.2, math.cos(math.radians(lat))))
    return f"{lat - dlat:.5f},{lon - dlon:.5f},{lat + dlat:.5f},{lon + dlon:.5f}"


def build_overpass_query(lat: float, lon: float, radius_km: float, category_id: str,
                         keyword: str, limit: int) -> str:
    """Build an Overpass query that returns a generous candidate pool.

    We over-fetch and rank locally, because in many cities only a small slice of
    listings carry phone/website tags. Scanning a big pool is what lets us
    surface the *contactable* businesses instead of an arbitrary first page.
    """
    box = bbox_for(lat, lon, radius_km)
    pool = int(min(4000, max(800, limit * 15)))

    if category_id == "custom" and keyword:
        kw = _escape_regex(keyword)
        clauses = [f'  nwr["name"~"{kw}",i]({box});']
        for key in POI_KEYS:
            clauses.append(f'  nwr["{key}"~"{kw}",i]({box});')
    elif category_id == "all":
        clauses = [f'  nwr["{k}"]["name"]({box});' for k in POI_KEYS]
    else:
        cat = CATEGORY_BY_ID.get(category_id)
        tags = cat["tags"] if cat else [("shop", "yes")]
        clauses = [f'  nwr["{k}"="{v}"]({box});' for k, v in tags]

    body = "\n".join(dict.fromkeys(clauses))
    return f"[out:json][timeout:120];\n(\n{body}\n);\nout center {pool};"


def _try_endpoint(endpoint: str, query: str, timeout: int = 150):
    s = _session()
    r = s.post(endpoint, data={"data": query}, timeout=timeout)
    if r.status_code != 200:
        raise RuntimeError(f"HTTP {r.status_code}")
    try:
        payload = r.json()
    except Exception:
        raise RuntimeError("not JSON")
    if not isinstance(payload, dict):
        raise RuntimeError("unexpected payload")
    els = payload.get("elements")
    # Overpass signals trouble with a "remark" field or a malformed payload.
    if not isinstance(els, list) or (els and not isinstance(els[0], dict)):
        raise RuntimeError(str(payload.get("remark") or "no usable elements")[:80])
    return [e for e in els if isinstance(e, dict)], endpoint


def fetch_overpass(query: str, budget_seconds: int = 170) -> tuple[list[dict], str]:
    """Ask the public Overpass mirrors for data, with a retry budget.

    Free mirrors get busy and occasionally answer 429/504, so we walk the list,
    retry a second round, and only give up once the budget is spent.
    """
    deadline = time.time() + budget_seconds
    attempts: list[str] = []

    for round_no in range(2):
        for endpoint in OVERPASS_ENDPOINTS:
            remaining = deadline - time.time()
            if remaining < 15:
                break
            try:
                return _try_endpoint(endpoint, query, timeout=int(min(120, remaining)))
            except Exception as exc:
                attempts.append(f"{endpoint.split('/')[2]}: {str(exc)[:48]}")
                time.sleep(1.5)
        if time.time() < deadline - 20:
            time.sleep(3)

    raise RuntimeError(
        "OpenStreetMap's public servers are overloaded right now — this happens at peak times. "
        "Press Generate leads again in a few seconds. Details: " + " | ".join(dict.fromkeys(attempts))[:400]
    )


# --------------------------------------------------------------------------
# 3. normalise + qualify
# --------------------------------------------------------------------------
def score_lead(lead: dict) -> tuple[int, str, str, list[str]]:
    """Balanced qualification model: score 0-100, grade, priority + reasons."""
    score = 0
    reasons: list[str] = []

    if lead["name"]:
        score += 4
    if lead["phone"]:
        score += 30
        reasons.append("Phone number")
        if " / " in lead["phone"]:
            score += 5
            reasons.append("Multiple phones")
    if lead["website"]:
        score += 22
        reasons.append("Website")
    if lead["email"]:
        score += 10
        reasons.append("Email")
    if lead["street"]:
        score += 7
        reasons.append("Street address")
        if lead["housenumber"]:
            score += 5
            reasons.append("Building number")
    elif lead["area"]:
        score += 3
    if lead["opening_hours"]:
        score += 6
        reasons.append("Opening hours")
    if lead["latitude"] and lead["longitude"]:
        score += 4
    if lead["social"]:
        score += 4
        reasons.append("Social profile")
    if lead["brand"] or lead["wikidata"]:
        score += 3
        reasons.append("Verified brand")
    if lead["postcode"]:
        score += 3
    if lead["street"] and lead["city"]:
        score += 2

    score = max(0, min(100, score))
    grade = "A+" if score >= 85 else "A" if score >= 70 else "B" if score >= 55 else "C" if score >= 40 else "D"
    priority = "High" if score >= 70 else "Medium" if score >= 50 else "Low"
    return score, grade, priority, reasons


def normalise(elements: list[dict], city: dict, category_label: str) -> list[dict]:
    leads: list[dict] = []
    seen: set[str] = set()

    for el in elements:
        if not isinstance(el, dict):
            continue
        tags = el.get("tags") or {}
        if not tags or _is_closed(tags) or _is_noise(tags):
            continue
        name = _first(tags, "name", "name:en", "brand", "operator")
        if not name:
            continue

        lat = el.get("lat") or (el.get("center") or {}).get("lat")
        lon = el.get("lon") or (el.get("center") or {}).get("lon")

        full_address, area = _address(tags, city.get("name", ""), city.get("country", ""))
        osm_type = el.get("type", "node")
        osm_id = el.get("id")

        lead_phone = _phone(tags) or _phone({"phone": _salvage_phone(tags)})

        lead = {
            "lead_id": f"LF-{osm_type[0].upper()}{osm_id}",
            "name": name,
            "category": business_type(tags),
            "search_category": category_label,
            "city": city.get("name", ""),
            "country": city.get("country", ""),
            "phone": _phone(tags) or _phone({"phone": _salvage_phone(tags)}),
            "website": _website(tags),
            "email": _email(tags),
            "address": full_address,
            "area": area,
            "street": _first(tags, "addr:street"),
            "housenumber": _first(tags, "addr:housenumber"),
            "postcode": _first(tags, "addr:postcode"),
            "latitude": round(float(lat), 6) if lat else None,
            "longitude": round(float(lon), 6) if lon else None,
            "opening_hours": _first(tags, "opening_hours"),
            "social": _social(tags),
            "brand": _first(tags, "brand", "operator"),
            "wikidata": _first(tags, "wikidata", "wikipedia"),
            "source": "OpenStreetMap (ODbL)",
            "source_url": f"https://www.openstreetmap.org/{osm_type}/{osm_id}",
            "osm_type": osm_type,
            "osm_id": osm_id,
            "contactable": bool(lead_phone or _website(tags) or _email(tags)),
        }

        score, grade, priority, reasons = score_lead(lead)
        lead.update({
            "quality_score": score,
            "grade": grade,
            "priority": priority,
            "qualified": bool(lead["phone"] or lead["website"]),
            "score_reasons": reasons,
            "status": "New",
        })

        # de-duplicate: same business name + same phone/street
        dedupe_key = f"{_key(name)}|{_key(lead['phone']) or _key(lead['street'])}"
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        leads.append(lead)

    leads.sort(key=lambda x: (-x["quality_score"], x["name"].lower()))
    return leads


def _cache_key(city: dict, category_id: str, keyword: str, radius_km: float) -> str:
    raw = (f"{round(city.get('lat', 0), 2)}|{round(city.get('lon', 0), 2)}|"
           f"{category_id}|{keyword.lower().strip()}|{int(radius_km)}")
    return hashlib.sha1(raw.encode()).hexdigest()[:16]


def _cache_read(key: str):
    path = os.path.join(CACHE_DIR, key + ".json")
    if not os.path.exists(path):
        return None
    if time.time() - os.path.getmtime(path) > CACHE_TTL_SECONDS:
        return None
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return None


def _cache_write(key: str, leads: list[dict]) -> None:
    try:
        with open(os.path.join(CACHE_DIR, key + ".json"), "w", encoding="utf-8") as fh:
            json.dump(leads, fh, ensure_ascii=False)
    except Exception:
        pass


def run_search(city: dict, category_id: str, keyword: str, radius_km: float, limit: int) -> dict:
    if category_id == "custom":
        label = f"Custom: {keyword}" if keyword else "All businesses"
    else:
        label = CATEGORY_BY_ID.get(category_id, {}).get("label", category_id)

    started = time.time()
    cache_key = _cache_key(city, category_id, keyword, radius_km)
    cached = _cache_read(cache_key)
    elements_count = 0
    if cached:
        leads = cached
        endpoint = "cache"
        elements_count = len(cached)
    else:
        query = build_overpass_query(city["lat"], city["lon"], radius_km, category_id, keyword, limit)
        elements, endpoint = fetch_overpass(query)
        elements_count = len(elements)
        leads = normalise(elements, city, label)
        _cache_write(cache_key, leads)

    pool = len(leads)
    qualified_pool = [l for l in leads if l["qualified"]]
    # Return the strongest leads: every qualified one first (best score first),
    # then the best remaining by score, capped at the requested limit.
    ranked = qualified_pool + [l for l in leads if not l["qualified"]]
    leads = ranked[:limit]

    qualified = [l for l in leads if l["qualified"]]
    return {
        "leads": leads,
        "stats": {
            "found": len(leads),
            "qualified": len(qualified),
            "with_phone": sum(1 for l in leads if l["phone"]),
            "with_website": sum(1 for l in leads if l["website"]),
            "avg_score": round(sum(l["quality_score"] for l in leads) / len(leads), 1) if leads else 0,
            "a_tier": sum(1 for l in leads if l["grade"] in ("A+", "A")),
            "pool": pool,
            "pool_qualified": len(qualified_pool),
            "coverage": round(100 * len(qualified_pool) / pool, 1) if pool else 0,
            "elapsed": round(time.time() - started, 1),
            "queried_elements": elements_count,
            "mirror": endpoint,
            "cached": bool(cached),
        },
        "meta": {
            "city": city,
            "category": label,
            "category_id": category_id,
            "radius_km": radius_km,
            "limit": limit,
            "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "source": "OpenStreetMap contributors (ODbL 1.0)",
        },
    }
