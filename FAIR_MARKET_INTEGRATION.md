# Fair Market integration

DamSathi has been integrated into GrowthTwin as **Section 3 — Fair Market (ন্যায্য বাজার)**.

## Files added
- `app/static/fair-market.html`: dashboard page linked in the shared navigation.
- `app/api/fair_market.py`: `POST /fair-market/ask` API.
- `app/fair_market/`: isolated copy of the DamSathi LangGraph agents, core helpers and data sources.
- `sql/fair_market_schema.sql`: Fair Market Supabase schema.

## Setup
1. Install updated dependencies: `pip install -r requirements.txt`.
2. Add `GROQ_API_KEY` and `GROQ_MODEL` to `.env`; reuse GrowthTwin's `SUPABASE_URL` and `SUPABASE_SERVICE_KEY`.
3. Run `sql/fair_market_schema.sql` in Supabase SQL Editor.
4. Import prices and policy documents using the DamSathi ingestion scripts/process. No prices are fabricated by the integration.
5. Start GrowthTwin and open `/fair-market.html`.

The UI/API integration is complete, but live results require populated Fair Market Supabase tables and valid provider credentials.
