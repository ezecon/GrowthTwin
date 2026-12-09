"""Pull Bangladesh WFP food prices from HDX HAPI into `prices`.
Run: python -m app.fair_market.sources.hapi   (needs HAPI_EMAIL in .env; no account required)"""
import base64, os
from datetime import date, timedelta
import httpx
from ..core import sb, crop_key

BASE = "https://hapi.humdata.org"
PATHS = [os.getenv("HAPI_PATH") or "/api/v2/food-security-nutrition-poverty/food-prices-market-monitor",
         "/api/v1/food/food-price"]  # v2 path verified in HAPI docs; v1 kept as fallback
SRC, LIMIT = "hapi-wfp", 10000  # 10,000 is the API maximum

def _fetch():
    ident = base64.b64encode(f"damsathi:{os.environ['HAPI_EMAIL']}".encode()).decode()
    with httpx.Client(timeout=60) as c:
        for path in PATHS:
            rows, offset = [], 0
            while True:
                r = c.get(BASE + path, params={"location_code": "BGD", "output_format": "json",
                                               "limit": LIMIT, "offset": offset, "app_identifier": ident,
                                               "start_date": (date.today() - timedelta(days=730)).strftime("%Y-%m")})
                if r.status_code == 404 and offset == 0:
                    break  # try next path
                r.raise_for_status()
                data = r.json().get("data", [])
                rows += data
                if len(data) < LIMIT:
                    return rows
                offset += LIMIT
    raise SystemExit("HAPI price endpoint not found. Check https://hapi.humdata.org/docs and set HAPI_PATH.")

def main():
    out = []
    for r in _fetch():
        crop = crop_key(r.get("commodity_name"))
        date = (r.get("reference_period_start") or "")[:10]
        if (not crop or not date or r.get("price") is None
                or (r.get("currency_code") or "BDT") != "BDT"
                or "kg" not in (r.get("unit") or "kg").lower()):
            continue
        out.append({"crop": crop, "market": r.get("market_name"),
                    "district": r.get("admin2_name") or r.get("admin1_name") or r.get("market_name"),
                    "date": date, "price_type": (r.get("price_type") or "retail").lower(),
                    "price": float(r["price"]), "unit": "KG", "source": SRC,
                    "lat": r.get("lat"), "lon": r.get("lon")})
    sb().table("prices").delete().eq("source", SRC).execute()  # idempotent refresh
    for i in range(0, len(out), 500):
        sb().table("prices").insert(out[i:i + 500]).execute()
    print(f"{len(out)} rows -> prices (source={SRC})")

if __name__ == "__main__":
    main()
