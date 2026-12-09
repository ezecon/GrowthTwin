# Architecture
Browser (static HTML/CSS/JS) → FastAPI REST API → SQLAlchemy 2.0 → SQLite for development / PostgreSQL for deployment.

## Domains
- Identity: User, Role, JWT, Argon2
- Farmer: FarmerProfile, profile endpoint, own reports
- Catalog: Product directory and metadata
- Evidence: Evidence records with source, type, URL/document reference and reviewer flag
- Trust review: controlled product status and reviewer notes
- Reporting: farmer-submitted concerns; admin review workflow

## Trust semantics
`verified` means an authorized reviewer has assessed sufficient recorded evidence under the platform's review policy. `unverified` means evidence is insufficient or not reviewed. `under_review` means a review is in progress. `suspicious` means evidence raises a concern and needs investigation; it is not a definitive counterfeit finding.
