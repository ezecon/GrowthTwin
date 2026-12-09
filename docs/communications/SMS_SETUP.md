# SMS Setup — Plot Twin outbound alerts only

GrowthTwin uses SMS only for outbound Plot Twin alerts. It does not accept inbound SMS questions and does not send Crop Advice replies over SMS.

## Provider configuration

Choose one provider:

### Nishchit

```env
SMS_PROVIDER=nishchit
NISHCHIT_API_KEY=your_api_key
NISHCHIT_API_URL=https://api.nishchit.tech/v1/messages
SMS_MAX_CHARS=200
```

### Custom webhook adapter

```env
SMS_PROVIDER=webhook
SMS_WEBHOOK_URL=https://your-sms-adapter.example/send
SMS_MAX_CHARS=200
```

The adapter receives a JSON body containing `to` and `text`. Protect the adapter endpoint with your own authentication and HTTPS.

### Disable live SMS

```env
SMS_PROVIDER=none
```

In this mode, GrowthTwin records the alert event but does not deliver an SMS.

## Farmer setup

1. Sign in to GrowthTwin.
2. Open Plot Twin and select a plot.
3. In plot settings, enter the farmer's active Bangladesh mobile number.
4. Enable SMS alerts and save the plot settings.
5. Trigger or wait for a Plot Twin alert and confirm provider delivery in the provider dashboard.

Only the configured urgent/action alert flow sends SMS. Provider acceptance is not proof that the handset received the message; check delivery receipts where available.

## Security and operations

- Keep provider keys server-side in `.env`; never put them in frontend JavaScript.
- Use HTTPS for custom webhook adapters.
- Keep idempotency enabled to reduce duplicate alert delivery.
- Do not configure TextBee or an inbound SMS webhook for Crop Advice in this project version.
