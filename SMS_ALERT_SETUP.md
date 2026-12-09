> **Current architecture note (December 2026):** This file covers the legacy Nishchit Plot Twin alert path. Interactive Crop Advice SMS is handled separately by TextBee. See [`docs/communications/SMS_SETUP.md`](docs/communications/SMS_SETUP.md) for the complete current setup.

# GrowthTwin Plot Twin SMS Alerts (Nishchit)

SMS is reserved for Plot Twin alerts only. Crop Advice is not sent by SMS.

## Render environment variables

Set these in the Render service's Environment page (do not commit API keys):

```env
SMS_PROVIDER=nishchit
SMS_MAX_CHARS=200
NISHCHIT_API_URL=https://api.nishchit.tech/v1/messages
NISHCHIT_API_KEY=<your Nishchit live API key>
```

Save changes and deploy/restart the service.

## Enable alerts per plot

1. Open Plot Twin and select a plot.
2. In that plot's Settings, enable **জরুরি SMS**.
3. Enter the Bangladeshi mobile number for that plot (for example `01712345678`).
4. Save.

Each plot stores its own phone number. The number is masked in the plot response/UI.

## Which alerts are sent

Only `critical` and `action` Plot Twin alerts are sent by SMS. `info` alerts are not sent. At most three urgent alerts are sent per processing call.

The send request returns `accepted` when Nishchit accepts the API request. This does not prove that a handset received the SMS. Some Bangladesh routes do not provide delivery receipts. A Nishchit webhook is optional for tracking subsequent status events; it is not required to send SMS.

## Safe testing

Use an `nk_test_` key first if available. Test numbers and test-mode behavior are described in Nishchit's documentation. Switch to `nk_live_` only after a successful test, because live sends consume credits.

Do not paste API keys into source files, frontend code, screenshots, or ZIP archives. Keep them in Render environment variables and a local untracked `.env` only.
