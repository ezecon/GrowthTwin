# Communication environment variables

| Variable | Purpose |
|---|---|
| `WHATSAPP_ACCESS_TOKEN` | Meta Cloud API access token |
| `WHATSAPP_PHONE_NUMBER_ID` | Meta WhatsApp phone-number ID |
| `WHATSAPP_VERIFY_TOKEN` | GET webhook challenge secret |
| `WHATSAPP_APP_SECRET` | POST webhook signature verification |
| `WHATSAPP_NUMBER` | Business number displayed to farmers |
| `WHATSAPP_ALERT_TEMPLATE` | Approved template for business-initiated alerts outside the 24-hour window |
| `WHATSAPP_TEMPLATE_LANG` | Template language code |
| `WHATSAPP_GRAPH_VERSION` | Meta Graph API version |
| `SMS_PROVIDER` | `none`, `nishchit`, or `webhook` |
| `SMS_WEBHOOK_URL` | Optional custom outbound SMS adapter URL |
| `SMS_MAX_CHARS` | Maximum outbound SMS text length |
| `NISHCHIT_API_KEY` | Nishchit provider credential |
| `NISHCHIT_API_URL` | Nishchit API endpoint |

Keep all credentials server-side. SMS is used only for outbound Plot Twin alerts. There are no inbound SMS credentials or TextBee settings in the active project.
