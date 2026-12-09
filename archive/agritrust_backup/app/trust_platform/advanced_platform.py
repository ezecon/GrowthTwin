from __future__ import annotations
from datetime import datetime, date
from pathlib import Path
from statistics import median
from difflib import SequenceMatcher
import os, re, uuid, mimetypes, threading

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy import desc
from PIL import Image, ImageOps, UnidentifiedImageError

from .config import settings
from .database import get_db
from .deps import current_user, admin_user
from .models import (
    User, Role, Product, VerificationStatus, FarmerProfile, OCRScan,
    RiskAssessment, Report, ReportAttachment, PriceObservation,
    FarmerAlert, ReportReviewEvent
)

router = APIRouter(prefix="/api/v1", tags=["scanning-risk-community"])

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_IMAGE_BYTES = min(max(settings.max_upload_mb, 1), 12) * 1024 * 1024

def _safe_storage_path(kind: str, suffix: str) -> tuple[Path, str]:
    root = Path(settings.upload_dir).resolve()
    folder = root / kind
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}{suffix}"
    path = (folder / name).resolve()
    if root not in path.parents:
        raise HTTPException(400, "Invalid storage path")
    return path, str(path)

async def _save_image(file: UploadFile, kind: str) -> tuple[str, str, str]:
    original = (file.filename or "upload").replace("\\", "/").split("/")[-1][:255]
    suffix = Path(original).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(415, "Only JPG, PNG and WEBP images are accepted")
    raw = await file.read(MAX_IMAGE_BYTES + 1)
    if not raw or len(raw) > MAX_IMAGE_BYTES:
        raise HTTPException(413, f"Image must be between 1 byte and {MAX_IMAGE_BYTES // (1024*1024)} MB")
    try:
        from io import BytesIO
        im = Image.open(BytesIO(raw))
        im.verify()
        im = Image.open(BytesIO(raw))
        im = ImageOps.exif_transpose(im).convert("RGB")
        if im.width < 120 or im.height < 120:
            raise HTTPException(422, "Image resolution is too small; use a clearer package photo")
        im.thumbnail((2400, 2400))
        path, stored = _safe_storage_path(kind, ".jpg")
        im.save(path, format="JPEG", quality=88, optimize=True)
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, ValueError):
        raise HTTPException(415, "Uploaded file is not a valid supported image")
    return stored, original, "image/jpeg"

def _extract_fields(text: str) -> dict:
    compact = re.sub(r"\s+", " ", text or "").strip()
    reg = re.search(r"\bAP[\s\-–]?\d{2,6}\b", compact, re.I)
    batch = re.search(r"\b(?:batch|lot)\s*(?:no\.?|number|#)?\s*[:\-]?\s*([A-Z0-9\-\/]{3,30})", compact, re.I)
    expiry = re.search(r"\b(?:exp(?:iry)?|use before)\s*[:\-]?\s*(\d{1,2}[\/\-]\d{2,4}|\d{4}[\/\-]\d{1,2})", compact, re.I)
    mfg = re.search(r"\b(?:mfg|manufactured)\s*[:\-]?\s*(\d{1,2}[\/\-]\d{2,4}|\d{4}[\/\-]\d{1,2})", compact, re.I)
    return {
        "registration_number": re.sub(r"\s+", "", reg.group(0)).upper() if reg else None,
        "batch_number": batch.group(1).strip() if batch else None,
        "expiry_text": expiry.group(1) if expiry else None,
        "manufacture_date_text": mfg.group(1) if mfg else None,
        "brand_candidates": [],
        "manufacturer_candidates": [],
    }

def _run_qr(path: str) -> list[str]:
    try:
        import cv2
        image = cv2.imread(path)
        if image is None: return []
        detector = cv2.QRCodeDetector()
        decoded = []
        try:
            ok, values, points, _ = detector.detectAndDecodeMulti(image)
            if ok:
                decoded.extend([v for v in values if v])
        except Exception:
            value, points, _ = detector.detectAndDecode(image)
            if value: decoded.append(value)
        return list(dict.fromkeys(decoded))[:20]
    except Exception:
        return []

def _run_barcode(path: str) -> list[str]:
    # Optional zbar backend; absence must not fail the scan.
    try:
        from pyzbar.pyzbar import decode
        from PIL import Image as PILImage
        return [x.data.decode("utf-8", "replace") for x in decode(PILImage.open(path))][:20]
    except Exception:
        return []

# EasyOCR is loaded lazily so the API can still start when optional vision
# dependencies have not been installed. The reader is reused across scans.
_EASYOCR_READER = None
_EASYOCR_LOCK = threading.Lock()

def _get_easyocr_reader():
    global _EASYOCR_READER
    if _EASYOCR_READER is None:
        with _EASYOCR_LOCK:
            if _EASYOCR_READER is None:
                import easyocr
                # Bengali and English are both required for Bangladesh packaging.
                _EASYOCR_READER = easyocr.Reader(["bn", "en"], gpu=False, verbose=False)
    return _EASYOCR_READER

def _run_ocr(path: str) -> tuple[str, float | None, str, str]:
    """Read Bangla + English package text with EasyOCR; never requires Tesseract."""
    engine = "easyocr:bn+en"
    try:
        reader = _get_easyocr_reader()
        results = reader.readtext(path, detail=1, paragraph=False)
        words, scores = [], []
        for item in results:
            if len(item) < 3:
                continue
            word = str(item[1]).strip()
            try:
                confidence = float(item[2])
            except (TypeError, ValueError):
                continue
            if word:
                words.append(word)
                scores.append(max(0.0, min(1.0, confidence)))
        if not words:
            return "", None, engine, "no_text_detected"
        average = sum(scores) / len(scores) if scores else None
        return " ".join(words)[:20000], average, engine, "completed"
    except ImportError:
        return "", None, engine, "dependency_missing"
    except Exception:
        # Keep the scan available; OCR failure must not crash image upload.
        return "", None, engine, "unavailable_or_failed"

def _match_product(db: Session, fields: dict) -> Product | None:
    reg = fields.get("registration_number")
    if not reg: return None
    normalized = re.sub(r"[^A-Z0-9]", "", reg.upper())
    rows = db.query(Product).filter(Product.category == "pesticide").all()
    for p in rows:
        candidate = re.sub(r"[^A-Z0-9]", "", (p.registration_number or "").upper())
        if candidate and candidate == normalized:
            return p
    return None

def _parse_expiry(value: str | None) -> date | None:
    if not value: return None
    for fmt in ("%m/%Y", "%m-%Y", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m", "%Y-%m"):
        try:
            parsed = datetime.strptime(value, fmt).date()
            if fmt in ("%m/%Y", "%m-%Y"): return parsed.replace(day=1)
            return parsed
        except ValueError:
            pass
    return None

@router.post("/scans", status_code=201)
async def create_scan(file: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    stored, original, _ = await _save_image(file, "scans")
    text, confidence, engine, ocr_status = _run_ocr(stored)
    fields = _extract_fields(text)
    qr = _run_qr(stored)
    barcodes = _run_barcode(stored)
    matched = _match_product(db, fields)
    scan = OCRScan(user_id=user.id, image_path=stored, original_filename=original,
        extracted_text=text[:20000], extracted_fields=fields, qr_payloads=qr + barcodes,
        ocr_engine=engine, ocr_status=ocr_status, average_confidence=confidence,
        matched_product_id=matched.id if matched else None)
    db.add(scan); db.commit(); db.refresh(scan)
    return {
        "id": scan.id, "ocr_status": scan.ocr_status, "ocr_engine": scan.ocr_engine,
        "average_confidence": scan.average_confidence, "extracted_text": scan.extracted_text,
        "extracted_fields": scan.extracted_fields, "qr_payloads": scan.qr_payloads,
        "matched_product": {"id": matched.id, "name": matched.name, "registration_number": matched.registration_number} if matched else None,
        "message": "OCR output is a draft. Confirm extracted values manually before relying on them."
    }

@router.get("/scans/mine")
def my_scans(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.query(OCRScan).filter_by(user_id=user.id).order_by(desc(OCRScan.created_at)).limit(100).all()
    return [{"id":s.id,"original_filename":s.original_filename,"ocr_status":s.ocr_status,
             "matched_product_id":s.matched_product_id,"created_at":s.created_at.isoformat()} for s in rows]

@router.get("/scans/{scan_id}")
def scan_detail(scan_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = db.get(OCRScan, scan_id)
    if not s: raise HTTPException(404, "Scan not found")
    if s.user_id != user.id and user.role != Role.admin: raise HTTPException(403, "Not allowed")
    return {"id":s.id,"ocr_status":s.ocr_status,"ocr_engine":s.ocr_engine,
            "average_confidence":s.average_confidence,"extracted_text":s.extracted_text,
            "extracted_fields":s.extracted_fields,"qr_payloads":s.qr_payloads,
            "matched_product_id":s.matched_product_id,"created_at":s.created_at.isoformat()}

@router.get("/scans/{scan_id}/image")
def scan_image(scan_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = db.get(OCRScan, scan_id)
    if not s: raise HTTPException(404, "Scan not found")
    if s.user_id != user.id and user.role != Role.admin: raise HTTPException(403, "Not allowed")
    path = Path(s.image_path)
    if not path.is_file(): raise HTTPException(404, "Image no longer available")
    return FileResponse(path, media_type="image/jpeg", filename=s.original_filename)

@router.post("/scans/{scan_id}/assess")
def assess_scan(scan_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = db.get(OCRScan, scan_id)
    if not s: raise HTTPException(404, "Scan not found")
    if s.user_id != user.id and user.role != Role.admin: raise HTTPException(403, "Not allowed")
    score, reasons, limitations, price_anomaly = 0, [], [], False
    fields = s.extracted_fields or {}
    product = db.get(Product, s.matched_product_id) if s.matched_product_id else None
    if fields.get("registration_number") and not product:
        score += 25; reasons.append("Extracted registration number did not match the current local reference database.")
        limitations.append("The reference database may be incomplete or outdated; this is not proof of counterfeiting.")
    elif not fields.get("registration_number"):
        score += 8; reasons.append("No registration number was extracted.")
        limitations.append("The number may be absent from the photographed side or missed by OCR.")
    else:
        reasons.append("Registration number matched a product record in the local reference database.")
        if product.status != VerificationStatus.verified:
            limitations.append("The matched database record itself is not marked verified.")
    expiry = _parse_expiry(fields.get("expiry_text"))
    if fields.get("expiry_text") and expiry is None:
        score += 5; reasons.append("Expiry text was detected but could not be interpreted.")
    elif expiry and expiry < date.today():
        score += 30; reasons.append("The detected expiry date appears to be in the past; manually confirm the printed date.")
    if s.average_confidence is not None and s.average_confidence < 0.55:
        score += 10; reasons.append("OCR confidence is low; extracted fields may be inaccurate.")
    elif s.ocr_status != "completed":
        limitations.append("OCR engine unavailable or unsuccessful; package fields could not be assessed reliably.")
    if product:
        latest = (db.query(PriceObservation)
                  .filter_by(product_id=product.id)
                  .order_by(desc(PriceObservation.observed_on)).first())
        if latest:
            # Compare only like-for-like observations: same unit, market and district.
            comparable_q = db.query(PriceObservation).filter(
                PriceObservation.product_id == product.id,
                PriceObservation.unit == latest.unit,
                PriceObservation.market_name == latest.market_name,
                PriceObservation.district == latest.district,
            ).order_by(desc(PriceObservation.observed_on)).limit(30)
            observations = comparable_q.all()
            if len(observations) >= 5:
                values = [x.amount_bdt for x in observations]
                baseline = median(values[1:]) if len(values) > 1 else 0
                if baseline > 0 and abs(latest.amount_bdt - baseline) / baseline > 0.30:
                    price_anomaly = True; score += 10
                    reasons.append("The latest recorded price differs by more than 30% from the median of comparable observations with the same unit, market and district.")
                    limitations.append("Pack size and product formulation are not represented separately in the current price schema; treat this as a review signal, not proof of overpricing.")
    score = min(score, 100)
    level = "low" if score < 20 else ("moderate" if score < 45 else "high")
    if not reasons: reasons.append("No configured risk indicators were detected from the available scan fields.")
    limitations.append("This rules-based assessment is a triage aid, not a laboratory test, official certification or counterfeit determination.")
    assessment = RiskAssessment(scan_id=s.id, score=score, level=level, reasons=reasons,
                                limitations=list(dict.fromkeys(limitations)), price_anomaly=price_anomaly)
    db.add(assessment); db.commit(); db.refresh(assessment)
    return {"assessment_id":assessment.id,"score":score,"level":level,"reasons":reasons,
            "limitations":assessment.limitations,"price_anomaly":price_anomaly,
            "matched_product": {"id":product.id,"name":product.name,"status":product.status.value} if product else None}

@router.get("/scans/{scan_id}/assessments")
def scan_assessments(scan_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = db.get(OCRScan, scan_id)
    if not s: raise HTTPException(404, "Scan not found")
    if s.user_id != user.id and user.role != Role.admin: raise HTTPException(403, "Not allowed")
    rows = db.query(RiskAssessment).filter_by(scan_id=scan_id).order_by(desc(RiskAssessment.created_at)).all()
    return [{"id":x.id,"score":x.score,"level":x.level,"reasons":x.reasons,"limitations":x.limitations,"created_at":x.created_at.isoformat()} for x in rows]

@router.post("/community/reports", status_code=201)
async def create_community_report(
    description: str = Form(...), product_id: int | None = Form(None),
    district: str | None = Form(None), upazila: str | None = Form(None),
    location_details: str | None = Form(None), file: UploadFile | None = File(None),
    user: User = Depends(current_user), db: Session = Depends(get_db)
):
    if len(description.strip()) < 10 or len(description) > 5000:
        raise HTTPException(422, "Description must contain 10–5000 characters")
    if product_id and not db.get(Product, product_id): raise HTTPException(404, "Product not found")
    location = ", ".join(x.strip() for x in [upazila, district, location_details] if x and x.strip()) or None
    report = Report(user_id=user.id, product_id=product_id, description=description.strip(),
                    location=location, status="submitted")
    db.add(report); db.flush()
    if file and file.filename:
        stored, original, ctype = await _save_image(file, "reports")
        db.add(ReportAttachment(report_id=report.id, file_path=stored, original_filename=original, content_type=ctype))
    db.commit(); db.refresh(report)
    return {"id":report.id,"status":report.status,"message":"Report submitted for review. Submission is an allegation, not a finding."}

@router.get("/community/reports/mine")
def community_reports_mine(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.query(Report).filter_by(user_id=user.id).order_by(desc(Report.created_at)).limit(100).all()
    return [{"id":r.id,"product_id":r.product_id,"description":r.description,"location":r.location,
             "status":r.status,"created_at":r.created_at.isoformat()} for r in rows]

@router.get("/admin/community/reports")
def admin_community_reports(user: User = Depends(admin_user), db: Session = Depends(get_db)):
    rows = db.query(Report).order_by(desc(Report.created_at)).limit(500).all()
    return [{"id":r.id,"user_id":r.user_id,"product_id":r.product_id,"description":r.description,
             "location":r.location,"status":r.status,"created_at":r.created_at.isoformat(),
             "attachments":db.query(ReportAttachment).filter_by(report_id=r.id).count()} for r in rows]

@router.patch("/admin/community/reports/{report_id}")
def admin_review_community_report(report_id: int, status: str = Query(...), note: str = "",
                                  user: User = Depends(admin_user), db: Session = Depends(get_db)):
    allowed = {"submitted","investigating","needs_information","referred","resolved","dismissed"}
    if status not in allowed: raise HTTPException(422, "Invalid report status")
    report = db.get(Report, report_id)
    if not report: raise HTTPException(404, "Report not found")
    old = report.status; report.status = status
    db.add(ReportReviewEvent(report_id=report.id, admin_id=user.id, old_status=old, new_status=status, note=note[:2000] or None))
    db.commit()
    return {"id":report.id,"old_status":old,"status":report.status}

@router.post("/admin/alerts", status_code=201)
def create_alert(payload: dict, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    title = str(payload.get("title","")).strip(); body = str(payload.get("body","")).strip()
    severity = payload.get("severity","info")
    if len(title) < 3 or len(title) > 200 or len(body) < 5 or len(body) > 5000: raise HTTPException(422, "Invalid title/body")
    if severity not in ["info","warning","urgent"]: raise HTTPException(422, "Invalid severity")
    a = FarmerAlert(title=title, body=body, severity=severity,
        district=(payload.get("district") or None), upazila=(payload.get("upazila") or None),
        created_by=user.id, is_active=True)
    db.add(a); db.commit(); db.refresh(a)
    return {"id":a.id,"severity":a.severity}

@router.get("/alerts")
def farmer_alerts(user: User = Depends(current_user), db: Session = Depends(get_db)):
    profile = db.query(FarmerProfile).filter_by(user_id=user.id).first()
    district = (profile.district or "").lower() if profile else ""
    upazila = (profile.upazila or "").lower() if profile else ""
    rows = db.query(FarmerAlert).filter_by(is_active=True).order_by(desc(FarmerAlert.created_at)).limit(100).all()
    visible = [a for a in rows if (not a.district or a.district.lower()==district) and (not a.upazila or a.upazila.lower()==upazila)]
    return [{"id":a.id,"title":a.title,"body":a.body,"severity":a.severity,"district":a.district,"upazila":a.upazila,"created_at":a.created_at.isoformat()} for a in visible]

@router.patch("/admin/alerts/{alert_id}")
def toggle_alert(alert_id: int, is_active: bool, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    a = db.get(FarmerAlert, alert_id)
    if not a: raise HTTPException(404, "Alert not found")
    a.is_active = is_active; db.commit()
    return {"id":a.id,"is_active":a.is_active}

@router.post("/admin/prices", status_code=201)
def add_price_observation(payload: dict, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    try:
        product_id = int(payload["product_id"]); amount = float(payload["amount_bdt"])
    except (KeyError, ValueError, TypeError):
        raise HTTPException(422, "product_id and numeric amount_bdt are required")
    if amount <= 0 or amount > 100000000: raise HTTPException(422, "Invalid price amount")
    if not db.get(Product, product_id): raise HTTPException(404, "Product not found")
    unit = str(payload.get("unit","")).strip()
    source = str(payload.get("source_name","")).strip()
    if not unit or not source: raise HTTPException(422, "unit and source_name are required")
    p = PriceObservation(product_id=product_id, amount_bdt=amount, unit=unit,
        market_name=payload.get("market_name"), district=payload.get("district"),
        source_name=source, source_url=payload.get("source_url"), created_by=user.id)
    db.add(p); db.commit(); db.refresh(p)
    return {"id":p.id,"product_id":p.product_id,"amount_bdt":p.amount_bdt,"unit":p.unit}

@router.get("/admin/phase6/readiness")
def readiness(user: User = Depends(admin_user), db: Session = Depends(get_db)):
    from .models import DataSource, ProductSourceLink, ImportBatch
    return {
        "users":db.query(User).count(),"products":db.query(Product).count(),
        "data_sources":db.query(DataSource).count(),"source_links":db.query(ProductSourceLink).count(),
        "pending_source_reviews":db.query(ProductSourceLink).filter_by(review_status="pending").count(),
        "scans":db.query(OCRScan).count(),"assessments":db.query(RiskAssessment).count(),
        "farmer_reports":db.query(Report).count(),"alerts":db.query(FarmerAlert).count(),
        "uploads_directory_configured":bool(settings.upload_dir),
        "production_secret_configured":settings.secret_key != "CHANGE_ME_IN_PRODUCTION",
        "environment":settings.environment,
        "note":"Readiness counters are operational indicators, not a security certification."
    }
