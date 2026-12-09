# GrowthTwin WhatsApp Crop Advice + Plot Twin

## What changed
- The existing WhatsApp webhook and Cloud API sender remain in use.
- Existing WhatsApp Crop Advice flow remains available for any supported sender.
- Account-linked WhatsApp numbers can now ask Plot Twin status questions in Bengali/English-like keyword triggers, and receive the plot's Twin summary.
- Plot Twin access is gated by the farmer's verified WhatsApp link (`WhatsApp verification code` flow); unlinked users cannot see plot data.
- If a linked farmer has multiple active plots, the bot asks the farmer to choose by number rather than guessing.
- SMS code path was not changed.

## Supported Plot Twin prompts
Examples: `আমার জমির অবস্থা`, `সেচ দিতে হবে?`, `মাটির অবস্থা`, `Plot Twin report`, `plot report`, `আমার প্লটের রিপোর্ট`.

## Link account
1. Log into GrowthTwin.
2. Generate a WhatsApp linking code from the existing messaging link-code API/UI.
3. Send `LINK 123456` to the configured shared WhatsApp number.
4. The link record associates the verified sender phone with that GrowthTwin user ID.

## Meta Cloud API setup
Set the existing `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN`, and (recommended) `WHATSAPP_APP_SECRET`, and `WHATSAPP_NUMBER` in deployment environment. Register `/messaging/whatsapp/webhook` for webhook verification and message events. This code cannot send live messages until valid Meta credentials and webhook setup are supplied.

## Validation
Compilation succeeded. Existing messaging tests: 15 passed; 2 failed in the bundled environment: one image-diagnosis test (test fixture image was rejected by the image validation path) and the HTTP integration test because `langgraph` is not installed. These are not newly added Plot Twin tests and need environment/test-fixture resolution before full validation.
