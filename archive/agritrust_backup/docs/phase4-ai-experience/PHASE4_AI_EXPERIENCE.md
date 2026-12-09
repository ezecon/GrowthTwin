# GrowthTwin Phase 4 — AI Experience

Phase 4 improves the user experience of the existing Crop Advice, FairMarket and AgriTrust modules. It is an interface and workflow enhancement; it does not claim that an unavailable AI model, price feed, official registry or OCR engine is connected.

## 1. Crop Advice / DamSathi

- Adds an AI-assistant introduction, prompt starters and a conversation transcript.
- Keeps the existing `POST /advisor/analyze` multi-round question flow and existing report renderer.
- Displays farmer prompts, follow-up answers and the returned report headline in the transcript.
- “নতুন আলোচনা” clears the local transcript and starts a fresh advisor session.
- Starter prompts only populate the input; the farmer must submit them.
- Report calculations, confidence, evidence and expert-review flags remain supplied by the existing backend.

## 2. FairMarket

- Keeps the existing `POST /fair-market/ask` request and response contract.
- Retains price comparison, offer-vs-fair-price, loss estimate, voice input and quantity recalculation.
- Adds a compact evidence strip based only on returned `facts.as_of`, `facts.sources` and `facts.basis` values.
- If the backend does not return a date or source, the UI says so instead of inventing provenance.
- Existing warnings remain visible. Prices are still only as current and complete as the configured FairMarket data sources.

## 3. AgriTrust

- Keeps the existing image scan, OCR, assessment, manual correction, product match and feedback workflow.
- Adds an OCR metadata strip using the scan response's `ocr_engine`, `ocr_status` and `average_confidence` fields.
- Does not convert OCR confidence into a product authenticity guarantee. The existing risk assessment and limitations remain visible.
- Existing EasyOCR optional dependency behavior and server-side image validation are unchanged.

## Files changed

- `app/static/index.html` — Crop Advice transcript and prompt starters; FairMarket evidence strip; AgriTrust OCR metadata; CSS cache version.
- `app/static/gt-ui.css` — responsive Phase 4 AI Experience styles, including light-theme adjustments.
- `docs/phase4-ai-experience/PHASE4_AI_EXPERIENCE.md` — this document.

## API contracts used

- Crop Advice: `POST /advisor/analyze`
- FairMarket: `POST /fair-market/ask`
- AgriTrust scan: `POST /agritrust/scans` (through the existing frontend API helper), followed by the existing scan assessment endpoint.

No new API endpoints, database tables or environment variables are introduced by Phase 4.

## Verification

Static HTML/JavaScript syntax and CSS brace checks should be run after changes. A complete end-to-end test still requires the project's configured Python dependencies, authentication mode, external data providers, OCR dependencies and a running backend. Real-time prices and OCR results must be verified against the deployed configuration before a live demonstration.
