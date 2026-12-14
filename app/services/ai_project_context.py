"""Build a privacy-scoped snapshot of the current farmer's GrowthTwin data for AI chat."""
import asyncio
import logging
from ..core.db import get_supabase

log = logging.getLogger("growthtwin.ai_context")


def _safe_rows(client, table, columns, filters=(), order=None, limit=10):
    q = client.table(table).select(columns)
    for method, key, value in filters:
        q = getattr(q, method)(key, value)
    if order:
        q = q.order(order[0], desc=order[1])
    return (q.limit(limit).execute().data or [])


async def build_farmer_context(user) -> str:
    """Only fetch rows owned by user.id. Market price tables are public reference data."""
    client = get_supabase()
    if client is None:
        return "Supabase live farmer data is not configured for this deployment."

    sections = []
    try:
        plots = await asyncio.to_thread(_safe_rows, client, "twin_plots",
            "id,name,crop_id,status,day,state,updated_at", (("eq", "user_id", user.id),), ("updated_at", True), 12)
        plot_ids = [str(p.get("id")) for p in plots if p.get("id")]
        if plots:
            lines = []
            for p in plots:
                state = p.get("state") or {}
                lines.append({"plot_id":p.get("id"),"name":p.get("name"),"crop_id":p.get("crop_id"),
                    "status":p.get("status"),"day":p.get("day"),"state_summary":{k:state.get(k) for k in ("health","soil","area_decimal","date","config") if k in state},
                    "updated_at":p.get("updated_at")})
            sections.append("CURRENT USER PLOTS (private; only this authenticated user's rows): " + str(lines))
        else:
            sections.append("CURRENT USER PLOTS: no saved plot rows were found for this account.")
    except Exception as exc:
        log.info("AI context plot lookup skipped: %s", exc); plot_ids=[]

    try:
        harvests = await asyncio.to_thread(_safe_rows, client, "harvest_records",
            "plot_id,crop_id,soil,area,yield_kg,yield_kg_per_decimal,revenue,cost,profit,days,health,outcome,source,start_date,created_at",
            (("eq", "user_id", user.id),), ("created_at", True), 10)
        sections.append("CURRENT USER HARVEST RECORDS (private; only this authenticated user's rows): " + str(harvests or "none found"))
    except Exception as exc:
        log.info("AI context harvest lookup skipped: %s", exc)

    if plot_ids:
        try:
            readings = await asyncio.to_thread(_safe_rows, client, "sensor_readings",
                "plot_id,source,device_id,timestamp,temperature_c,humidity_pct,calibrated_moisture_pct,quality,reality_gap",
                (("in_", "plot_id", plot_ids),), ("timestamp", True), 12)
            sections.append("LATEST SENSOR READINGS FOR THE CURRENT USER'S OWN PLOTS (source must be preserved as real/simulation): " + str(readings or "none found"))
        except Exception as exc:
            log.info("AI context sensor lookup skipped: %s", exc)

    # Market prices are public reference records; never expose the private FairMarket queries table.
    for table, cols in (("prices", "crop,market,district,date,price_type,price,unit,source"),
                        ("fair_prices", "crop,level,price,unit,date,source")):
        try:
            rows = await asyncio.to_thread(_safe_rows, client, table, cols, (), ("date", True), 8)
            if rows:
                sections.append(f"PUBLIC MARKET PRICE SNAPSHOT FROM {table} (check date/source and price level): " + str(rows))
        except Exception as exc:
            log.info("AI context public price lookup skipped for %s: %s", table, exc)

    return "\n".join(sections)[:8500]
