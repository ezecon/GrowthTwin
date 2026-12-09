"""Daily prices from the MOA Krishi Seba portal (public API, no login), all markets.
Run: python -m app.fair_market.sources.moa_portal [YYYY-MM-DD] [--force]   (auto-refresh also calls run())
Only clean rows are kept: kg-based retail, quintal-based wholesale (converted to per kg), consistent low/avg/high."""
import json, pathlib, sys, time
from concurrent.futures import ThreadPoolExecutor
import httpx
from ..core import sb, crop_key, today_bd

BASE = "https://moa-services.com/agri-service/"
URL = BASE + "crop-price-info/reports/price-report/market-daily-price-report"
SCROLL = BASE + "crop-price-info/reports/price-report/daily-price-scroll"
HEAD = {"Accept": "application/json, text/plain, */*", "Content-Type": "application/json",
        "Origin": "https://moa-services.com",
        "Referer": "https://moa-services.com/market-directory/market-daily-price-report",
        "accessMenuName": "Market Daily Price Report", "accessUserId": "0", "accessUsername": ""}
DROP = pathlib.Path(__file__).resolve().parents[1] / "data" / "moa_dropdowns.json"
SRC = "moa-portal"
# (price_type, avg, low, high, unit field, accepted unit ids, divisor to get per-kg)
KINDS = [("retail", "r_avgPriceAvg", "r_lowestPrice", "r_highestPrice", "unit_retail", {2, 18}, 1),
         ("wholesale", "w_avgPriceAvg", "w_lowestPrice", "w_highestPrice", "unit_wholesale", {1}, 100)]

def _f(x):
    try:
        v = float(x)
        return v if v > 0 else None
    except (TypeError, ValueError):
        return None

def clean_rows(item, names, market, district, day):
    com = names.get(item.get("commodity_id"))
    crop = crop_key((com or {}).get("text_en"))
    if not crop:
        return []
    out = []
    for kind, avg, lo, hi, unit_f, units, div in KINDS:
        a, l, h = _f(item.get(avg)), _f(item.get(lo)), _f(item.get(hi))
        if a is None or item.get(unit_f) not in units:
            continue
        if l and h and (l > h or not (l <= a <= h)):  # portal data-entry errors
            continue
        out.append({"crop": crop, "market": market, "district": district, "date": day, "price_type": kind,
                    "price": round(a / div, 2), "unit": "KG", "source": SRC})
    return out

def _payload(m, day):
    return {"division_id": [m["division_id"]], "district_id": [m["district_id"]], "upazila_id": [m["upazila_id"]],
            "market_id": [m["value"]], "price_type_id": ["Wholesale", "Retail"], "select_type": "Daily",
            "year": 0, "month_id": 0, "week_id": 0, "price_date": day}

def latest_date(client):
    r = client.get(SCROLL, headers=HEAD)
    r.raise_for_status()
    dates = [x["price_date"][:10] for x in r.json().get("data") or [] if x.get("price_date")]
    if not dates:
        raise RuntimeError("Portal has no published date right now; existing data kept.")
    return max(dates)

def _fetch(client, m, day):
    for attempt in range(3):
        try:
            r = client.post(URL, headers=HEAD, json=_payload(m, day))
            r.raise_for_status()
            j = r.json()
            time.sleep(0.3)  # polite
            return (j.get("data") or []) if j.get("success") is not False else []
        except Exception:
            time.sleep(2 * (attempt + 1))
    return []

def run(day=None, force=False):
    D = json.loads(DROP.read_text(encoding="utf-8"))["data"]
    names = {c["value"]: c for c in D["commodityNameList"]}
    dist = {d["value"]: d["text_en"] for d in D["districtList"]}
    with httpx.Client(timeout=45) as client:
        day = day or latest_date(client)
        # A past day is final (Fri/Sat and holidays publish nothing new): skip it once loaded.
        # Today's data can still grow while markets report during the day, so it is re-fetched.
        if (not force and day < today_bd().isoformat()
                and sb().table("prices").select("id").eq("source", SRC).eq("date", day).limit(1).execute().data):
            print(f"{day} already loaded (latest published day)"); return
        def one(m):
            rows = _fetch(client, m, day)
            return [x for it in rows for x in clean_rows(it, names, m.get("text_en"), dist.get(m["district_id"]), day)]
        with ThreadPoolExecutor(4) as ex:
            out = [x for part in ex.map(one, D["marketList"]) for x in part]
    if len(out) < 50:
        raise RuntimeError(f"Only {len(out)} valid rows for {day}; existing data kept.")
    sb().table("prices").delete().eq("source", SRC).eq("date", day).execute()  # idempotent per day
    for i in range(0, len(out), 500):
        sb().table("prices").insert(out[i:i + 500]).execute()
    print(f"{len(out)} rows for {day} (source={SRC})")

def probe_growers():
    """Does the portal serve farmer-received (Growers) prices through this endpoint? Prints raw samples."""
    D = json.loads(DROP.read_text(encoding="utf-8"))["data"]
    with httpx.Client(timeout=45) as client:
        day = latest_date(client)
        for variant in (["Growers"], ["Grower"], [3]):
            hit = False
            for m in D["marketList"][:80]:
                pl = _payload(m, day); pl["price_type_id"] = variant
                rows = client.post(URL, headers=HEAD, json=pl).json().get("data") or []
                time.sleep(0.3)
                if rows:
                    print(f"variant {variant} OK, market {m.get('text_en')}, {len(rows)} rows. First row:")
                    print(json.dumps(rows[0], ensure_ascii=False)); hit = True; break
            if not hit:
                print(f"variant {variant}: no rows in the first 80 markets")

def main():
    if "--probe-growers" in sys.argv:
        return probe_growers()
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    try:
        run(args[0] if args else None, "--force" in sys.argv)
    except RuntimeError as e:
        print(e)

if __name__ == "__main__":
    main()
