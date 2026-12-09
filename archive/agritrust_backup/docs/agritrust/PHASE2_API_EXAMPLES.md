# Phase 2 API examples

## Create a source (admin bearer token)
```bash
curl -X POST http://127.0.0.1:8000/api/v1/admin/data/sources \
 -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
 -d '{"name":"Sample source","authority":"DAE","category":"pesticide","source_type":"official_public_database","url":"https://prism.dae.gov.bd/pesticide-list","access_method":"manual","refresh_frequency":"monthly"}'
```

## Import a CSV
```bash
curl -X POST http://127.0.0.1:8000/api/v1/admin/data/import-csv \
 -H "Authorization: Bearer $TOKEN" \
 -F "source_id=1" -F "file=@product_import.csv"
```

## Review an imported source record
```bash
curl -X PATCH "http://127.0.0.1:8000/api/v1/admin/data/review/1?decision=accepted&notes=Compared%20with%20official%20record" \
 -H "Authorization: Bearer $TOKEN"
```\n