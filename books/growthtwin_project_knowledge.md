# GrowthTwin Project Knowledge Base

## Product identity and architecture
GrowthTwin is a bilingual (Bangla/English) smart agriculture platform for Bangladesh. Backend: Python FastAPI. Frontend: plain HTML, CSS and JavaScript served from app/static; it is not a React application. Supabase provides authentication, persistent records and pgvector RAG. Groq is the primary LLM provider (configured model values are in environment variables); xAI Grok is an optional text-only fallback. The embedding model is intfloat/multilingual-e5-small (384 dimensions).

## Active product areas
1. Hero and service overview.
2. Sensor Monitoring and Irrigation: Real / Simulation switch. Real means trusted ESP32/device telemetry only; Simulation/manual values are test values and must never be described as real telemetry. Sensor readings include calibrated soil moisture, temperature, humidity, ADC, quality and reality-gap metadata. Irrigation and solar/energy advice are recommendations unless a separately configured physical controller is present.
3. Crop Advice: helps select suitable crops and plan cultivation from farmer-provided land, soil, season, water and crop information. It may use agricultural RAG references; do not invent crop yields or guarantee profit.
4. GrowthTwin AI Assistant: floating chat agent at the bottom-right, text and optional image input. It can answer general and agriculture questions. When RAG is enabled, it uses Supabase pgvector references and the platform knowledge corpus. It can use the signed-in farmer's own permitted plot, harvest, sensor and public market data.
5. Plot Twin: digital plot lifecycle simulator, crop stage, health, daily logs, irrigation/input actions, events/alerts, photo review and experiment tools. Plot records are owned by user_id.
6. FairMarket: market-price and offer analysis. Market prices are public market data; farmer-specific or private query records must not be disclosed to other users.
7. WhatsApp/SMS: WhatsApp is a separate messaging integration. SMS is outbound Plot Twin alert delivery only; there is no inbound SMS Crop Advice workflow.
8. Farmer Trust (কৃষকের ভরসা): anonymized harvest outcome comparisons. Aggregates are hidden until at least TRUST_MIN_FARMERS (default 5) distinct farmers have completed the selected crop. Never expose farmer names or IDs in aggregate answers.
9. Expert review and admin controls.

## Sensor and irrigation behavior
- Sensor data table: sensor_readings. Each reading belongs to a plot_id and contains source (real or simulation), device_id, sequence, timestamp, raw_moisture_adc, temperature_c, humidity_pct, calibrated_moisture_pct, quality and reality_gap.
- Real readings are accepted through the device ingestion flow and require the configured SENSOR_INGEST_TOKEN. A missing ESP32/device means no live real readings are available.
- Simulation readings are for testing and must be labelled simulation/manual. Never merge them with real telemetry.
- Plot Twin stores plot state in twin_plots.state, daily records in twin_logs.record and events in twin_events.payload.
- Irrigation/solar decisions are advisory unless a physical actuator integration is explicitly configured. Never claim the pump has been switched on by the web application merely because a recommendation is shown.

## Crop advice and agricultural RAG
- RAG table: rag_chunks; vector function: match_rag_chunks(query_embedding, match_count, filter_crop).
- RAG citations use source and optional page. Explain when no relevant reference is found. Do not fabricate a citation, official recommendation, dosage, yield, or price.
- Crop requirement and rotation reference data are in app/csv_data/crop_requirements.csv and app/csv_data/rotation_rules.csv. Cost and price assumptions are in app/csv_data/prices_costs.csv and may be indicative rather than live. State the source/date and uncertainty where available.
- For pesticide dosage or disease treatment, request crop, growth stage, location and product label details where needed; advise label-compliant local expert confirmation. Image symptoms are not definitive diagnosis.

## FairMarket data
- FairMarket schema is sql/fair_market_schema.sql. Public price tables include prices (crop, market, district, date, price_type, price, unit, source) and fair_prices (crop, level, price, unit, date, source).
- A price is only as current as its recorded date and source. Distinguish producer, wholesale and retail levels. Never present a sample/fallback value as a verified live market price.

## Supabase data ownership and privacy
- Authenticated user identity is resolved by current_user. Private farmer data must always be filtered by the authenticated user id or through plot ids owned by that user.
- twin_plots contains user_id and state. harvest_records contains user_id, plot_id, crop_id, area, yield_kg, yield_kg_per_decimal, revenue, cost, profit, days, health, outcome and source. sensor_readings is accessed only through plot ids belonging to that user.
- Never expose another farmer's plot, sensor, harvest, phone, messaging, or account data. Admin/expert access is not a reason to reveal personal data in an ordinary farmer chat.
- channel_links and channel_link_codes are private messaging/linking tables; never reveal OTPs, access tokens, secrets, or other users' phone numbers.

## Communication integrations
- WhatsApp Cloud API requires Meta credentials, webhook verification and a public callback URL. The 24-hour customer-service window and approved templates may affect outbound messages.
- SMS scope is outbound Plot Twin alerts only. SMS provider configuration may be none, Nishchit or a configured webhook. Do not suggest inbound SMS chat as an active feature.

## Useful API routes
- POST /ai/chat: General AI assistant; multipart prompt, use_rag and optional image.
- GET /health: service health.
- GET /twin/meta: crop and soil metadata.
- GET/POST /twin/plots: list/create current user's plots.
- GET /twin/plots/{pid}: plot details, subject to ownership checks.
- Plot Twin subroutes provide actions, logs, events, sensor readings and reality-gap information; all plot access is ownership checked.
- POST /fair-market/ask: FairMarket question/offer analysis.
- /messaging routes handle WhatsApp linking/status/webhook; SMS is outbound alerts only.
- /expert routes handle expert review and admin functions.

## Environment and operation
- SUPABASE_URL and SUPABASE_SERVICE_KEY configure server-side Supabase access. Keep the service key server-side only; never send it to browser code or include it in answers.
- GROQ_API_KEY configures Groq; GROQ_MODEL and GROQ_VISION_MODEL select text and image models. XAI_API_KEY enables optional text fallback.
- AUTH_REQUIRED must be true in production. Development header identity is for local development only.
- SENSOR_INGEST_TOKEN protects trusted device ingestion.
- Run `uvicorn app.main:app --reload` for local development after installing requirements and configuring .env. Run supabase/schema.sql and sql/fair_market_schema.sql in the Supabase SQL editor for required tables/functions.

## Answering policy for GrowthTwin questions
Answer in the user's language. Separate (A) project documentation/code facts, (B) live Supabase records, and (C) general agricultural knowledge. If live data is missing, say it is unavailable; do not fill the gap with guesses. Mention dates for prices and sensor readings. Do not claim a hardware device, WhatsApp message, SMS, or pump action succeeded unless the relevant recorded status confirms it.
