# API reference
Interactive OpenAPI docs: `/docs`.

Public:
- GET `/health`
- POST `/api/v1/auth/register`
- POST `/api/v1/auth/login`
- GET `/api/v1/products`
- GET `/api/v1/products/{id}`

Authenticated:
- GET `/api/v1/auth/me`
- GET `/api/v1/dashboard`
- PATCH `/api/v1/farmer/profile`
- POST `/api/v1/reports`
- GET `/api/v1/reports/mine`

Admin:
- POST `/api/v1/admin/bootstrap` (one-time bootstrap only)
- GET `/api/v1/admin/summary`
- GET `/api/v1/admin/users`
- PATCH `/api/v1/admin/users/{id}/active?active=true|false`
- GET `/api/v1/admin/reports`
- PATCH `/api/v1/admin/reports/{id}?status=investigating`
- POST `/api/v1/products`
- PATCH `/api/v1/products/{id}`
- POST `/api/v1/products/{id}/evidence`


## Phases 3–6
- `POST /api/v1/scans` — authenticated multipart package image.
- `GET /api/v1/scans/mine` — own scan history.
- `GET /api/v1/scans/{id}` — own scan details.
- `GET /api/v1/scans/{id}/image` — authorized private image access.
- `POST /api/v1/scans/{id}/assess` — explainable rules assessment.
- `POST /api/v1/community/reports` — complaint with optional image evidence.
- `GET /api/v1/community/reports/mine` — own complaints.
- `GET /api/v1/admin/community/reports` — admin investigation queue.
- `PATCH /api/v1/admin/community/reports/{id}` — admin status workflow.
- `POST /api/v1/admin/alerts` and `GET /api/v1/alerts` — in-app alerts.
- `POST /api/v1/admin/prices` — price observations.
- `GET /api/v1/admin/phase6/readiness` — operational readiness counters.
