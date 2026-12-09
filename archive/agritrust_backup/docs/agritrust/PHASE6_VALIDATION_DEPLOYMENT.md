# Phase 6 — Validation, security and deployment

## Local run
1. Install base dependencies from `backend/requirements.txt`.
2. Install optional scanning packages from `backend/requirements-vision.txt`.
3. Install `requirements-vision.txt`; pre-cache EasyOCR Bengali and English model weights. No Tesseract installation is needed.
4. Copy `.env.example` to `.env`; set a long random SECRET_KEY, DATABASE_URL, CORS_ORIGINS and UPLOAD_DIR.
5. Run `alembic upgrade head`.
6. Seed Phase 2 sources with `python seed_phase2_sources.py`.
7. Run `uvicorn app.main:app --host 127.0.0.1 --port 8000`.
8. In another terminal run `python -m http.server 5500` from `frontend/`.

## Production checklist
- Set `ENVIRONMENT=production`; use a cryptographically random secret and rotate any exposed secret.
- Use PostgreSQL, TLS, restrictive CORS, secure reverse proxy and HTTPS.
- Keep uploads on private persistent storage or object storage; never serve upload folder publicly.
- Add malware scanning, content moderation, retention policy, encrypted backups and restore drills.
- Configure request rate limits, reverse-proxy body limits, structured logs, error monitoring and alerting.
- Use a non-root service account and least-privilege database credentials.
- Remove or disable the bootstrap-admin endpoint after creating the first administrator; do not use a public secret in a URL query string.
- Review all farmer-submitted allegations before publishing any public notice.
- Obtain appropriate consent and define retention/deletion policies for personal data and package photos.
- Perform a security review and field pilot before real public launch.

## Pilot validation plan
- Collect consented package photos across seed, fertilizer and pesticide categories, districts, lighting and camera qualities.
- Build human-reviewed OCR ground truth for Bangla and English.
- Report character/field exact-match accuracy, registration-number precision/recall, QR decode rate and failure rate by category.
- Have agricultural experts label evidence-based suspicious indicators; measure false-positive and false-negative rates.
- Do not train supervised counterfeit classification until independently confirmed labels exist.
- Run a limited pilot with agricultural officers/experts and farmer groups; define escalation contacts before public warnings.

## Readiness endpoint
`GET /api/v1/admin/phase6/readiness` returns operational counters and configuration indicators. It is not a compliance or security certification.\n