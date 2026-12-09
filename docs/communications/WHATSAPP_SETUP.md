# WhatsApp Setup — Meta Cloud API

WhatsApp is separate from SMS. It supports Crop Advice conversations, image messages, and Plot Twin queries for a phone number that has been linked to a GrowthTwin account.

## Meta configuration

Set these server-side variables:

```env
WHATSAPP_ACCESS_TOKEN=...
WHATSAPP_PHONE_NUMBER_ID=...
WHATSAPP_VERIFY_TOKEN=...
WHATSAPP_APP_SECRET=...
WHATSAPP_NUMBER=8801XXXXXXXXX
WHATSAPP_GRAPH_VERSION=v21.0
```

Configure the Meta webhook URL:

`https://<your-https-host>/messaging/whatsapp/webhook`

Subscribe to the `messages` webhook field. The GET webhook verifies Meta's challenge; POST requests are checked using `X-Hub-Signature-256` when `WHATSAPP_APP_SECRET` is configured. Use an HTTPS tunnel for local testing.

## Farmer linking — no LINK command

1. The farmer signs in to GrowthTwin, enters their Bangladesh mobile number in the WhatsApp / SMS section, and saves it to the account.
2. The farmer sends a normal first message (for example, `Hi`) to the GrowthTwin Business number. This opens Meta's 24-hour customer-service window.
3. In GrowthTwin's WhatsApp / SMS page, the signed-in farmer presses **WhatsApp verification code পাঠান**.
4. GrowthTwin sends a one-time OTP to the account's saved phone number through WhatsApp.
5. The farmer enters the OTP in the web app and presses **যাচাই ও সংযুক্ত**.
6. The server checks the OTP against the signed-in user, consumes it once, and links the WhatsApp sender number to that account.

The old `LINK 123456` inbound command is not part of the active flow. OTPs expire after 10 minutes and are bound to the requesting account. A wrong account cannot consume another user's OTP.

## Endpoints

- `PUT /auth/phone` — save the signed-in user's Bangladesh mobile number.
- `POST /messaging/link-request` — send an OTP to the signed-in account phone.
- `POST /messaging/link-verify` — verify OTP and link the number.
- `GET /messaging/status` — inspect link status.
- `DELETE /messaging/link` — unlink the number.
- `GET /messaging/whatsapp/webhook` — Meta verification.
- `POST /messaging/whatsapp/webhook` — inbound text/image messages.

## Meta 24-hour messaging window

The farmer must message the Business number before the app sends a free-form verification message. Business-initiated alerts outside the 24-hour window need an approved WhatsApp template; configure `WHATSAPP_ALERT_TEMPLATE` and its language if you want those alerts delivered. Without an approved template, the event may be recorded as `needs_template`.

## Test checklist

- Confirm Meta webhook verification returns the challenge.
- Send `Hi` from a test recipient and verify that GrowthTwin receives the webhook.
- Request the OTP from the signed-in web app and confirm it arrives at the account phone.
- Verify the OTP in the web app; confirm `/messaging/status` reports `linked: true`.
- Send a crop question and then a leaf image from the linked WhatsApp number.
- Ask a Plot Twin question and confirm only the linked user's own plots are returned.
- Test unlinking and confirm Plot Twin personal information is no longer accessible from that WhatsApp number.
