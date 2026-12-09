"""Dashboard feed: today's crop prices + farm news. Read-only, no auth needed for public market info."""
import csv, json, os, time
import xml.etree.ElementTree as ET
from pathlib import Path
import httpx
from fastapi import APIRouter

router = APIRouter(prefix="/dashboard", tags=["dashboard"])
CSV = Path(__file__).resolve().parent.parent / "csv_data"
_cache = {"t": 0, "v": None}
NAMES = {"boro": "বোরো ধান", "aman": "আমন ধান", "aus": "আউশ ধান", "wheat": "গম", "potato": "আলু", "maize": "ভুট্টা", "tomato": "টমেটো", "onion": "পেঁয়াজ"}


def _prices():
    try:  # MOA Krishi Seba portal rows, loaded by app.fair_market.sources.moa_portal into Supabase "prices"
        from ..fair_market.core import sb
        d = sb().table("prices").select("date").eq("source", "moa-portal").order("date", desc=True).limit(1).execute().data
        if d:
            day = d[0]["date"]
            rows = sb().table("prices").select("crop,price").eq("source", "moa-portal").eq("date", day).eq("price_type", "retail").limit(3000).execute().data or []
            agg = {}
            for r in rows: agg.setdefault(r["crop"], []).append(float(r["price"]))
            top = sorted(agg.items(), key=lambda kv: -len(kv[1]))[:12]
            if top:
                return [{"crop": NAMES.get(k, k.replace("_", " ").title()), "price": round(sum(v) / len(v), 1), "unit": "tk/kg", "date": str(day), "markets": len(v)} for k, v in top], "moa"
    except Exception:
        pass
    out = []
    try:
        with open(CSV / "prices_costs.csv", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                raw = r.get("price_base") or r.get("price")
                if not raw:
                    continue
                out.append({"crop": NAMES.get(r.get("crop_id", ""), r.get("crop_id", "Unknown")), "price": float(raw), "unit": "tk/kg", "date": ""})
    except (OSError, ValueError, KeyError):
        pass
    return out[:12], "sample"


async def _news():
    items = []
    for url in [u.strip() for u in os.getenv("NEWS_RSS_URLS", "").split(",") if u.strip()]:
        try:
            async with httpx.AsyncClient(timeout=8, follow_redirects=True, headers={"User-Agent": "GrowthTwin/1.0"}) as c:
                response = await c.get(url)
                response.raise_for_status()
            root = ET.fromstring(response.content)
            for node in root.iter():
                if node.tag.rsplit("}", 1)[-1].lower() == "item":
                    fields = {child.tag.rsplit("}", 1)[-1].lower(): (child.text or "").strip() for child in list(node)}
                    title, link = fields.get("title"), fields.get("link")
                    if title:
                        items.append({"title": title, "url": link or "", "source": url.split("/")[2]})
                elif node.tag.rsplit("}", 1)[-1].lower() == "entry":
                    fields = {child.tag.rsplit("}", 1)[-1].lower(): (child.text or "").strip() for child in list(node)}
                    title = fields.get("title")
                    link = next((child.attrib.get("href") for child in list(node) if child.tag.rsplit("}", 1)[-1].lower() == "link"), "")
                    if title:
                        items.append({"title": title, "url": link, "source": url.split("/")[2]})
        except Exception:
            continue
    if items:
        # Deduplicate feeds that publish the same headline.
        unique = {item["title"]: item for item in items}
        return list(unique.values())[:6], "rss"
    try:
        sample = json.loads((CSV / "news.json").read_text(encoding="utf-8"))
        return sample[:6] if isinstance(sample, list) else [], "sample"
    except Exception:
        return [], "none"

@router.get("/feed")
async def feed(refresh: bool = False):
    if not refresh and _cache["v"] and time.time() - _cache["t"] < 600:
        return _cache["v"]
    p, ps = _prices(); n, ns = await _news()
    _cache.update(t=time.time(), v={"prices": p, "prices_source": ps, "news": n, "news_source": ns})
    return _cache["v"]
