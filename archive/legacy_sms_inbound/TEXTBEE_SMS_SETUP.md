# TextBee SMS Crop Advice setup

This integration is separate from Nishchit. Keep `SMS_PROVIDER=nishchit` for Plot Twin alerts. TextBee is used only for incoming Crop Advice SMS and replies from the dedicated Android SIM.

## Backend environment variables

Set these in Render (or local `.env`):

```env
TEXTBEE_API_KEY=your_textbee_api_key
TEXTBEE_API_URL=https://api.textbee.dev/api/v1/gateway/send-sms
TEXTBEE_WEBHOOK_SECRET=your_webhook_subscription_secret_at_least_20_chars
SMS_MAX_CHARS=200
```

Never commit `.env` or share API keys.

## TextBee dashboard

1. Create a TextBee account and verify the email.
2. Install the official Android app from https://textbee.dev/download.
3. Register the dedicated Android phone as a device in the TextBee dashboard. Grant SMS permissions and enable **Receive SMS**. Keep the phone powered on, connected to the internet, and exempt the app from battery optimization.
4. Create an API key and put it in `TEXTBEE_API_KEY`.
5. In Webhooks, create a subscription with URL `https://YOUR-RENDER-DOMAIN/messaging/textbee/webhook`.
6. Select only `MESSAGE_RECEIVED`. Set a signing secret (at least 20 characters) and put the same value in `TEXTBEE_WEBHOOK_SECRET`. Use the timestamped `X-Textbee-Signature` v2 verification.
7. Deploy/restart the GrowthTwin service.

## Message flow

Farmer SMS -> TextBee Android SIM -> signed webhook -> `/messaging/textbee/webhook` -> existing `chat_flow.process_inbound()` Crop Advice pipeline -> TextBee send API -> farmer's original number.

Nishchit remains responsible for Plot Twin Alert SMS. This integration does not change WhatsApp.

## Endpoint behavior

The endpoint verifies `X-Textbee-Signature` v2 against the exact raw request body and rejects timestamps more than 5 minutes old. It queues AI work in a background task so TextBee receives a quick 2xx response. The stable `idempotencyKey` is passed into the existing channel conversation store to suppress webhook retries. Only Bangladeshi mobile sender numbers are processed.

TextBee accepts long SMS and splits them at carrier level (up to 9000 modified-UTF-8 bytes). The GrowthTwin sender does not cut Bangla question options at the old 200-character alert limit. A successful HTTP response is treated as accepted only when TextBee returns `data.success: true`; accepted does not mean handset delivery.

## Test checklist

- Send a test SMS from a second phone to the dedicated SIM.
- Confirm a `MESSAGE_RECEIVED` delivery in TextBee Webhooks > Deliveries.
- Confirm GrowthTwin logs show the inbound message was processed.
- Confirm the reply is sent from the dedicated SIM to the farmer's original number.
- Test a follow-up answer such as `1`, then `শুরু` to reset.

TextBee's Free plan currently has monthly and daily message caps shared by sent and received messages; check the live plan page before real farmer rollout. Android phone availability and carrier SMS charges still apply.
