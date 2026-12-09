# Phase 3 — Package scanning and OCR

- Uploads accept JPG, JPEG, PNG and WEBP, validate actual image content, normalize orientation and store a bounded JPEG copy.
- OCR engine: EasyOCR with Bengali (`bn`) and English (`en`); Tesseract and `pytesseract` are not used.
- EasyOCR is lazy-loaded once per API worker and configured for CPU (`gpu=False`).
- OCR output includes average detector confidence and is treated as a draft. Farmers/admins must confirm extracted values.
- QR extraction uses OpenCV. Optional 1D/2D barcode decoding uses `pyzbar` and may require native ZBar.
- Scan history and ownership checks protect scan details and image access.

## Install
From `backend`: `pip install -r requirements-vision.txt`. EasyOCR downloads model weights on first initialization unless they are pre-cached. For production, bake/cache weights during image build and test the Bengali/English models offline before deployment.

## Status values
`completed`, `no_text_detected`, `dependency_missing`, and `unavailable_or_failed`. A failed OCR operation does not imply a fake product.

## Known limitations
OCR quality depends on focus, glare, label curvature, font size, print quality and language mix. Registration, batch and expiry extraction use deterministic patterns and need a labeled Bangladesh packaging test set. No OCR output is an official verification.
