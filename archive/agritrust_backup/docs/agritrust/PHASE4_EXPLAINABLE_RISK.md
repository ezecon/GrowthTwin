# Phase 4 — Explainable trust and risk triage

The delivered implementation is a transparent, versioned rule-based baseline (`rules-v1`), not a trained ML classifier. There is no validated Bangladesh dataset of confirmed counterfeit/non-counterfeit packaging labels in this repository, so training or claiming model accuracy would be misleading.

## Signals currently implemented
- Extracted AP registration number absent from local pesticide product reference database.
- No registration number extracted.
- Expiry date appears to be in the past (manual confirmation required).
- Low OCR confidence.
- Recent product price differs by more than 30% from the median when at least five observations exist.

## Outputs
- 0–100 triage score and low/moderate/high level.
- Explicit reasons and limitations.
- Price anomaly separately flagged.
- Database match shown independently from physical package authenticity.

## Critical safeguards
- Missing database entry is not proof of counterfeit.
- OCR error is possible; extracted fields require manual review.
- A product-record match does not authenticate the physical package.
- Price anomaly may reflect pack size, unit, location, market or date differences.
- Do not display “genuine” or “counterfeit” as a model conclusion.

## Price observations
Admins can add observations through `POST /api/v1/admin/prices` with product_id, amount_bdt, unit, source_name, and optional market/district/source_url. Use comparable units and retain source provenance. Price anomaly scoring should be disabled in public decision-making until observations are validated and comparable.\n