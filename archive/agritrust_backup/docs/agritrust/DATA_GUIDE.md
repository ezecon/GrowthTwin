# AgriTrust: real data guide

AgriTrust can only say "matched" for products that are in its database. The quality of the data decides how useful it is.
Do not invent registration numbers. Use official sources.

## Where the data comes from
Source catalogue (seed it once): `python -m app.agritrust.seed_sources`. It lists DAE PRISM (pesticide list), the DAE
registered-pesticide documents, National Seed Board release records and fertilizer registration information.

## Steps
1. Download or copy the official list for one category (pesticide first, it has the most fakes).
2. Put it in a CSV using `app/agritrust/data/product_import_template.csv` as the header guide. Header aliases are accepted
   (`trade name`, `registration no`, `name of registration holder`, `generic name` ...).
3. Admin: `POST /agritrust/admin/data/import-csv` with `source_id` and the file. Duplicates are skipped; rejected rows are
   reported. Each row keeps a link to its source and a `pending` review status.
4. An admin reviews the rows and marks products `verified`. Scans only report "matched with a verified record" for those.
5. Re-import monthly. Record the source URL and publication date in the Evidence of each product.

## Demo data
`python -m app.agritrust.seed_demo` adds five clearly fake `DEMO-` products (`is_demo=true`, shown with a "ডেমো ডেটা" badge).
`python -m app.agritrust.seed_demo --remove` deletes them. Never leave demo rows in a production database.

## Measuring accuracy (for the paper/thesis)
1. Photograph 30+ real packets (different brands, angles, lighting, cheap phones). Include some expired and some not in the list.
2. Fill `labels.csv`: `image,registration_number,batch_number,expiry_text,expected_verdict`.
3. `python scripts/evaluate_agritrust.py labels.csv --images ./photos --out eval`
   Reports field accuracy, verdict accuracy, confusion matrix, attention precision/recall and the list of "unsafe verified" images
   (expected a warning but the system said verified). Drive that last number to zero before going live.
4. In production, the 👍/👎 buttons store farmer feedback. `GET /agritrust/admin/scan-feedback/summary` shows agreement by verdict.

## OCR engines
EasyOCR (Bangla + English) is the main engine (`requirements-vision.txt`). If it is not installed the server falls back to
Tesseract (`pytesseract`; install the `ben` language pack for Bangla). Force one with `AGRITRUST_OCR=easyocr|tesseract`.
Install the engine during image build, because EasyOCR downloads model weights on first use.
