# Webhook Configuration and Local Testing

## Meta WhatsApp

- Route: `GET/POST /messaging/whatsapp/webhook`
- GET verification token: `WHATSAPP_VERIFY_TOKEN`
- POST signature: `X-Hub-Signature-256`, validated with `WHATSAPP_APP_SECRET`
- Callback: `https://YOUR-NGROK-DOMAIN/messaging/whatsapp/webhook`

Configure the same callback and verify token in Meta Developer Dashboard and subscribe to the `messages` event.

## SMS

SMS is outbound only. GrowthTwin calls the configured Nishchit provider or custom outbound adapter when a Plot Twin alert is sent. There is no inbound SMS webhook.

## Local development

Start FastAPI:

```powershell
cd "path\to\GrowthTwin"
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000
```

Start ngrok in a second terminal:

```powershell
ngrok http 8000
```

Use the HTTPS forwarding hostname from ngrok. Free ngrok hostnames can change after restarting the tunnel; update Meta's webhook configuration whenever it changes.

## Important

- The API server must be running and reachable from the public callback URL.
- Do not use `localhost` or `127.0.0.1` in provider webhook configuration.
- Do not expose signing secrets or provider API keys.
- Confirm webhook delivery logs and GrowthTwin server logs.
