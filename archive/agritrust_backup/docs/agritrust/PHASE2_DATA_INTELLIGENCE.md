# AgriTrust AI — Phase 2: Official Data Intelligence

## Scope delivered
- Curated source registry (authority, URL, category, access method, refresh schedule, status).
- Admin source creation and update APIs.
- CSV ingestion with UTF-8/UTF-8 BOM support, 10 MB cap, required-field checks and category validation.
- Normalization of registration identifiers for duplicate detection.
- Conservative deduplication: same category + normalized registration number, with name/manufacturer fallback.
- Import batch audit: SHA-256, counts, errors, importer and timestamp.
- Product-to-source provenance links, raw source row retention and review queue.
- Admin acceptance/rejection/needs-correction workflow.
- Data-quality summary and product search endpoint.

## Official Bangladesh starting points
1. DAE PRISM pesticide list: https://prism.dae.gov.bd/pesticide-list
2. DAE website and pesticide list publications: https://dae.gov.bd/
3. Ministry of Agriculture / National Seed Board information: https://moa.gov.bd/
4. DAE fertilizer regulatory information: https://dae.gov.bd/

These are source catalogue starting points, not proof that every source offers an API or downloadable machine-readable registry. Record the exact document URL, edition/publication date, retrieval date and responsible authority for each import. Do not scrape in violation of site terms or bypass access controls.

## Important data-integrity policy
- A successful import means only that rows were parsed and stored.
- Imported products are always `unverified`.
- Admin review of a source record does not authenticate a physical package.
- Do not call a product counterfeit solely because it is missing from this database.
- Missing data means `unknown`, not fake.
- A source may be stale, incomplete, or scoped to a district/region; show its scope and freshness.
- Keep original source files and import batch metadata under controlled, backed-up storage in production.

## Run
From `backend/` with the virtual environment active:
```bash
python -m pip install -r requirements.txt
python -c "from app.database import Base, engine; Base.metadata.create_all(bind=engine)"
python seed_phase2_sources.py
uvicorn app.main:app --reload
```
For existing installations, run `alembic upgrade head` to apply migration `0002_phase2_data`. The migration creates the new Phase 2 tables without changing Phase 1 tables.

## Admin API
- `GET /api/v1/data/sources` — list public source catalogue
- `POST /api/v1/admin/data/sources` — create source (admin)
- `PATCH /api/v1/admin/data/sources/{id}` — update source (admin)
- `POST /api/v1/admin/data/import-csv` — multipart fields `source_id`, `file` (admin)
- `GET /api/v1/admin/data/import-batches` — import history (admin)
- `GET /api/v1/admin/data/review-queue` — pending source links (admin)
- `PATCH /api/v1/admin/data/review/{link_id}?decision=accepted|rejected|needs_correction&notes=...` — review (admin)
- `GET /api/v1/admin/data/quality` — quality metrics (admin)
- `GET /api/v1/data/search` — product search

## CSV mapping
Accepted aliases include product name/trade name/brand name, category, brand, company/registration holder, registration number and generic/ingredient columns. Keep a category column where possible. If a source is single-category, the source category is used when the CSV has no category.

## Known limits
- No live API connector is assumed.
- Source pages/documents must be manually checked and imported unless the authority provides an authorized export.
- CSV import is not a substitute for legal/regulatory validation.
- OCR, package scanning and AI counterfeit risk prediction are Phase 3/4.\n