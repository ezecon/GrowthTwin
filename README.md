# GrowthTwin — Smart Agriculture Platform

GrowthTwin is a bilingual (Bangla / English) agriculture platform built with FastAPI and a plain HTML/CSS/JavaScript frontend. The app keeps the existing hero experience and brings sensor monitoring, crop advice, a general AI assistant, Plot Twin, FairMarket, WhatsApp/SMS, farmer outcome insights, and expert review into one interface.

## Active product sections

1. **Hero** — existing hero section retained.
2. **Services + Sensor Monitoring** — service shortcuts plus a single Real / Simulation switch. Real telemetry is shown only from trusted device readings; manual simulation is kept separate.
3. **চাষের পরামর্শ** — structured crop planning and evidence-aware advisory flow.
4. **AI Assistant** — general text questions and optional image questions; Groq with optional RAG retrieval.
5. **Plot Twin** — plot lifecycle, actions, sensor readings, alerts, photo review, and experiment lab.
6. **FairMarket** — farmer price checking and market intelligence.
7. **WhatsApp / SMS** — farmer documentation and account linking; SMS is outbound Plot Twin alerts only.
8. **কৃষকের ভরসা** — anonymized harvest outcome comparison.
9. **বিশেষজ্ঞ** — expert review and admin controls.

AgriTrust is no longer part of the active GrowthTwin application. Its previous source and local data are preserved under `archive/agritrust_backup/` and are not imported or started by GrowthTwin.

## Requirements

- Python 3.11+ (3.12 recommended)
- FastAPI / Uvicorn
- Supabase (recommended for persistent auth, plots, RAG and market data)
- Groq API key for the general AI assistant; image questions need a vision-capable Groq model
- Meta WhatsApp Cloud API credentials for live WhatsApp
- Nishchit or a configured SMS webhook for live Plot Twin SMS alerts

## Run locally

```bash
python -m venv .venv
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill in the credentials you use. Do not commit `.env` or share its secrets.

```bash
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/`. API health: `http://127.0.0.1:8000/health`; API docs: `http://127.0.0.1:8000/docs`.

## Environment highlights

- `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `SUPABASE_ANON_KEY`, `AUTH_REQUIRED`
- `GROQ_API_KEY`, `GROQ_MODEL`, `GROQ_VISION_MODEL`
- `XAI_API_KEY` (text-only fallback if Groq is not configured)
- `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_APP_SECRET`, `WHATSAPP_NUMBER`
- `SMS_PROVIDER= nishchit|webhook|none`, `NISHCHIT_API_KEY` and optionally `SMS_WEBHOOK_URL`
- `SENSOR_INGEST_TOKEN` for trusted ESP32 ingestion

See `.env.example` and `docs/communications/` for the communication-provider settings.

## Important behavior

### Real / Simulation switch

- Switch OFF: real ESP32/device telemetry only.
- Switch ON: manual/simulated readings only.
- The selection is remembered in the browser.
- Simulation values are not written as real sensor readings and are not mixed into the real telemetry dashboard.

### General AI Assistant

`PUT /auth/phone` saves the signed-in user's mobile number in Supabase user metadata; the WhatsApp OTP step verifies control of that number.

`POST /ai/chat` accepts multipart form fields:
- `prompt` (required; can be empty if an image is attached)
- `use_rag` (`true` / `false`)
- `image` (optional JPEG / PNG / WebP, maximum 5 MB)

When RAG is enabled and Supabase `match_rag_chunks` is configured, relevant agriculture references and the bundled GrowthTwin Project Knowledge Base are added to the model context. The project knowledge corpus is automatically indexed into `rag_chunks` on the first RAG request (requires the existing Supabase table and embedding dependencies). The assistant also reads only the authenticated farmer’s own plots, harvest records and sensor readings, plus public `prices` / `fair_prices` rows when those tables exist. The answer includes the references retrieved for that request. If Groq is not configured, text-only requests can use the existing xAI client; image requests require Groq and a vision-capable model.

### WhatsApp linking

The old `LINK 123456` message command is removed from the active workflow. A signed-in user requests a verification OTP to the mobile number saved to their account from the WhatsApp / SMS page and enters that OTP in the web app. The code is single-use, expires after 10 minutes, and is bound to the requesting account. For Meta's 24-hour customer-service window, the farmer should first send a message to the GrowthTwin Business number before requesting the OTP.

### SMS scope

SMS is only used for outbound Plot Twin alerts. There is no inbound SMS Crop Advice route. WhatsApp remains a separate channel for Crop Advice, images and linked Plot Twin queries.

## Database setup

- Run `supabase/schema.sql` in the configured Supabase project for the GrowthTwin tables.
- Run `sql/fair_market_schema.sql` for FairMarket-specific tables and vector search function.
- RAG ingestion: `python -m scripts.ingest_rag` (see the script arguments and corpus under `books/`).

Farmer outcome distributions are hidden until at least five different farmers have completed the selected crop (`TRUST_MIN_FARMERS=5`).

## Tests

```bash
pytest -q
```

Some test modules import the full app and therefore require every package in `requirements.txt` (including `langgraph` and `supabase`). Unit tests for sensor, messaging and SolarFlow logic can be run independently after dependencies are installed.

## Project notes

- `PROJECT_CHANGES.md` describes the latest UI/API changes.
- `docs/communications/` contains the farmer and operator communication setup guides.
- `archive/` contains the retired AgriTrust source/data and old inbound-SMS/TextBee implementation for recovery only; none of these are active GrowthTwin routes.
