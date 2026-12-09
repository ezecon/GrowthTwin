# Communication testing and troubleshooting

## WhatsApp

1. Confirm `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN`, and `WHATSAPP_APP_SECRET` are set.
2. Confirm the Meta webhook points to `/messaging/whatsapp/webhook` and subscribes to `messages`.
3. Send `Hi` from the recipient phone to the Business number before requesting an OTP.
4. Sign in to GrowthTwin, request the OTP, and verify it in the web app.
5. Check `GET /messaging/status` for `linked: true`.
6. Send a text question and a supported image from that number.

If OTP delivery fails, check the Meta 24-hour window, phone-number ID, token permissions, webhook and provider logs. In local simulation mode, the API may report `simulated`; no real WhatsApp message was sent.

## SMS

1. Set `SMS_PROVIDER=nishchit` and `NISHCHIT_API_KEY`, or configure the custom `webhook` adapter.
2. Add a valid mobile number to a Plot Twin and enable SMS alerts.
3. Trigger an urgent/action alert and inspect the provider response and delivery receipt.
4. If `SMS_PROVIDER=none`, messages are only logged; no handset delivery occurs.

SMS is outbound Plot Twin alerts only. There is no inbound SMS Crop Advice endpoint.
