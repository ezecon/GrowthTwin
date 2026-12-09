# Phase 5 — Farmer reports and alerts

Phase 5 is integrated into the GrowthTwin `/agritrust` module. It uses the existing GrowthTwin login bridge and the AgriTrust database; farmers do not need a second account.

## Farmer experience

- Submit a complaint about a seed, fertilizer or pesticide product.
- Optionally attach a JPG, PNG or WEBP photo as evidence.
- Add district, upazila and shop/location details.
- View only the signed-in farmer's own complaint history and current status.
- Save district/upazila in the farmer profile to receive location-scoped in-app alerts.
- View global alerts and alerts matching the saved district/upazila.
- View aggregated area signals based on repeated reports. These are complaint signals, not proof that a product is counterfeit.

## Admin experience

- Review the complaint queue, reporter, product/location details and submitted evidence.
- Change status to `submitted`, `investigating`, `needs_information`, `referred`, `resolved` or `dismissed`.
- Add an optional review note; every status update creates a `report_review_events` audit entry.
- Inspect report review history.
- Publish global, district-scoped or upazila-scoped alerts with `info`, `warning` or `urgent` severity.
- Activate/deactivate previously published alerts.
- Review suggested area alerts generated from repeated reports; suggestions are drafts and require an administrator to publish them.

## API

All paths below are relative to `/agritrust` and require the normal GrowthTwin authentication headers/token.

| Method | Path | Permission | Purpose |
|---|---|---|---|
| POST | `/community/reports` | Farmer | Multipart complaint (`description`, optional `product_id`, `district`, `upazila`, `location_details`, optional `file`) |
| GET | `/community/reports/mine` | Farmer | Current farmer's complaints only |
| GET | `/community/reports/{report_id}/attachments/{attachment_id}` | Owner or admin | Securely retrieve evidence attachment |
| GET | `/admin/community/reports` | Admin | Investigation queue and attachment metadata |
| PATCH | `/admin/community/reports/{report_id}?status=...&note=...` | Admin | Change status and write audit event |
| GET | `/admin/community/reports/{report_id}/history` | Admin | Status audit history |
| POST | `/admin/alerts` | Admin | Publish an alert |
| GET | `/alerts` | Farmer | Active alerts filtered by saved district/upazila |
| GET | `/admin/alerts` | Admin | List active and inactive alerts |
| PATCH | `/admin/alerts/{alert_id}?is_active=true|false` | Admin | Activate/deactivate an alert |
| GET | `/area-signals` | Farmer | Aggregated repeated-report signal for the farmer's district |
| GET | `/admin/alerts/suggestions` | Admin | Draft alert suggestions from repeated reports |

The public attachment URL is not served as a static file. The API checks report ownership/admin permission and verifies that the stored path remains inside the configured upload directory.

## User workflow

1. Open **AgriTrust → অভিযোগ**.
2. Describe what happened in at least 10 characters; optionally choose a product, enter location and attach a photo.
3. Submit. The report appears under **আমার অভিযোগ** with its current status.
4. An administrator opens the same tab to investigate, checks evidence, adds a note and changes the status.
5. To notify an area, the administrator opens **AgriTrust → সতর্কতা**, creates or reviews a draft, selects severity and target area, then publishes it.
6. Farmers save their district/upazila in the alert tab and see matching in-app alerts.

## Important safeguards and limitations

- A farmer complaint is an allegation, not a regulator finding or proof of counterfeit product.
- Area signals count reports; they do not establish authenticity or guilt.
- Alert drafts must be reviewed. Public alerts should only be published by an authorized administrator after checking available evidence and wording.
- Attachments are optional and restricted to JPG/PNG/WEBP. The configured upload size limit applies.
- This phase delivers in-app alerts and API hooks only. SMS/WhatsApp delivery of AgriTrust community alerts is not configured; existing Plot Twin SMS and WhatsApp flows remain separate and unchanged.
- Set `AGRITRUST_UPLOAD_DIR` to private persistent storage in production. Do not expose the upload directory through StaticFiles or a public web server.
- Keep the GrowthTwin admin role restricted. The admin queue and alert controls are not available to ordinary farmers.
