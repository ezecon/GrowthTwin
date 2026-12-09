# AgriTrust integration

AgriTrust AI (Phases 1-6, EasyOCR build) is now **Section 5 - AgriTrust (কৃষি-উপকরণ যাচাই)** of GrowthTwin.

## What changed
- `app/agritrust/` - the AgriTrust backend as an isolated package (models, scans/OCR, risk triage, community reports, alerts, CSV data import).
- `app/agritrust/api.py` - everything is mounted under **`/agritrust/...`** (e.g. `/agritrust/products`, `/agritrust/scans`, `/agritrust/alerts`).
- `app/agritrust/deps.py` - **login is GrowthTwin's** (Supabase). AgriTrust's own register/login/JWT/bootstrap were removed. Each GrowthTwin user gets a local AgriTrust row on first use; GrowthTwin `admin` = AgriTrust admin, everyone else = farmer.
- `app/static/agritrust.html` + nav entry in `gt-shell.js` - the UI (scan, product search, complaints, alerts).
- `tests/test_agritrust.py`, `docs/agritrust/` (original phase docs; paths there use the old `/api/v1` prefix and now live under `/agritrust`).

## Setup
1. `pip install -r requirements.txt`
2. Optional, for reading package photos: `pip install -r requirements-vision.txt` (EasyOCR + PyTorch, heavy; first run downloads Bangla/English weights, so pre-warm at deploy time). Without it scans are saved and report `dependency_missing`.
3. Tables are created automatically at startup (`init_db`). Seed the source catalogue once: `python -m app.agritrust.seed_sources`.
4. Optional env (prefix `AGRITRUST_`): `DATABASE_URL`, `UPLOAD_DIR`, `MAX_UPLOAD_MB`. Defaults: SQLite file `agritrust.db`, uploads in `uploads/agritrust`.
5. Open `/agritrust.html`.

## Deploy notes (Fly.io)
- Default SQLite and the upload folder live on the machine disk, which is lost on redeploy and not shared between your 2 machines. Set `AGRITRUST_DATABASE_URL` to a Postgres URL (Supabase Postgres works) and mount a Fly volume (or move uploads to object storage) before real use.
- Pack the OCR stack into the image only if you need it; it adds roughly 1-2 GB.

## Limits carried over from AgriTrust (not fixed here)
- No live government registry; product records are what an admin imports/reviews. An empty product list is expected until you import data.
- Risk score is explainable rule-based triage, not a counterfeit classifier. OCR accuracy on real Bangladeshi packaging is unbenchmarked.
- Price comparison does not model pack size/formulation.
- `/agritrust/admin/*` endpoints exist (import CSV, review queue, alerts, prices) but the page has no admin UI yet; use `/docs`.
