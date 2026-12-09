# GrowthTwin platform update

## Active sections
1. Existing hero section (preserved)
2. Services + Sensor Monitoring (single Real / Simulation switch)
3. Crop Advice
4. General AI Assistant (text + optional image; Groq; optional RAG)
5. Plot Twin
6. FairMarket
7. WhatsApp / SMS documentation and account linking
8. কৃষকের ভরসা
9. Expert / Admin

## Sensor source switch
- OFF = Real sensor readings from trusted device telemetry only.
- ON = Simulation / manual test readings only.
- The source is persisted in browser local storage. Simulation data is never labelled or shown as real telemetry.
- The switch controls the existing real and simulation panes; irrigation and energy modules remain available as separate controls.

## General AI Assistant
- `POST /ai/chat` accepts multipart fields `prompt`, `use_rag`, and optional `image`.
- Supported images: JPEG, PNG, WebP; maximum 5 MB.
- Groq uses `GROQ_API_KEY` and `GROQ_MODEL`; image requests use `GROQ_VISION_MODEL`; text-only fallback uses the existing xAI settings when Groq is not configured.
- RAG uses the existing Supabase `match_rag_chunks` corpus when configured and relevant evidence is available.
- If Groq is not configured, image questions are not supported; configure a vision-capable Groq model.

## WhatsApp account linking
- The old `LINK 123456` inbound command is removed from the active workflow.
- A signed-in user saves their mobile number through the WhatsApp / SMS page (`PUT /auth/phone`), then requests a verification OTP to that number.
- The user first sends a WhatsApp message to the GrowthTwin Business number to open Meta's 24-hour conversation window, then requests the OTP from the web app and verifies it in the web app.
- Endpoints: `POST /messaging/link-request`, `POST /messaging/link-verify`, `GET /messaging/status`, `DELETE /messaging/link`.
- OTPs are single-use, expire after 10 minutes, and are bound to the requesting account.
- The account phone number is only linked after successful OTP verification. The WhatsApp Business credentials and webhook must be configured for live delivery.

## SMS scope
- SMS is outbound Plot Twin alert delivery only.
- Interactive inbound SMS Crop Advice is not part of the active product flow.
- WhatsApp remains a separate integration.

## Farmer Trust privacy
- Outcome distributions are hidden until at least five distinct farmers have completed the selected crop (`TRUST_MIN_FARMERS=5`).
- Farmer names and user IDs are not exposed in the aggregate response.

## AgriTrust removal and preservation
- AgriTrust UI and API router are no longer active in GrowthTwin.
- Its previous source, local database, and documentation are retained under `archive/agritrust_backup/` for recovery; they are not imported or started by the GrowthTwin app.
