from __future__ import annotations
from datetime import datetime, date, timedelta
from pathlib import Path
from statistics import median
from difflib import SequenceMatcher
import os, re, uuid, mimetypes, threading

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy import desc
from PIL import Image, ImageOps, UnidentifiedImageError

from . import verify
from .config import settings
from .database import get_db
from .deps import current_user, admin_user
from .models import (
    User, Role, Product, VerificationStatus, FarmerProfile, OCRScan,
    RiskAssessment, Report, ReportAttachment, PriceObservation,
    FarmerAlert, ReportReviewEvent, ScanFeedback
)

router = APIRouter(tags=["scanning-risk-community"])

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

def _ocr_easyocr(path: str) -> tuple[str, float | None, str]:
    reader = _get_easyocr_reader()
    words, scores = [], []
    for item in reader.readtext(path, detail=1, paragraph=False):
        if len(item) < 3: continue
        word = str(item[1]).strip()
        try: conf = float(item[2])
        except (TypeError, ValueError): continue
        if word:
            words.append(word); scores.append(max(0.0, min(1.0, conf)))
    return " ".join(words)[:20000], (sum(scores) / len(scores) if scores else None), "easyocr:bn+en"

def _ocr_tesseract(path: str) -> tuple[str, float | None, str]:
    import pytesseract
    langs = set(pytesseract.get_languages(config=""))
    lang = "+".join(x for x in ("ben", "eng") if x in langs) or "eng"
    data = pytesseract.image_to_data(Image.open(path), lang=lang, config="--psm 6", output_type=pytesseract.Output.DICT)
    words, scores = [], []
    for w, c in zip(data["text"], data["conf"]):
        w = (w or "").strip()
        try: c = float(c)
        except (TypeError, ValueError): continue
        if w and c >= 0:
            words.append(w); scores.append(c / 100.0)
    return " ".join(words)[:20000], (sum(scores) / len(scores) if scores else None), f"tesseract:{lang}"

def _run_ocr(path: str, known_regs: list[str] | None = None) -> tuple[str, float | None, str, str]:
    """Read Bangla + English package text. Tries the original photo, then contrast-enhanced variants, and keeps
    the best read (one that contains a registration number wins). EasyOCR is preferred; Tesseract is the fallback."""
    import tempfile
    engines = []
    if os.environ.get("AGRITRUST_OCR", "auto") in ("auto", "easyocr"): engines.append(_ocr_easyocr)
    if os.environ.get("AGRITRUST_OCR", "auto") in ("auto", "tesseract"): engines.append(_ocr_tesseract)
    engine_name, missing, best, failed = "unavailable", True, None, False
    with tempfile.TemporaryDirectory() as tmp:
        variants = [path] + verify.preprocess_variants(path, tmp)
        for engine in engines:
            try:
                limit = 2 if engine is _ocr_easyocr else len(variants)   # EasyOCR is slow on CPU: original + one variant
                for variant in variants[:limit]:
                    text, conf, name = engine(variant)
                    engine_name, missing = name, False
                    has_reg = bool(verify.extract_fields(text, known_regs or []).get("registration_number"))
                    rank = (1000 if has_reg else 0) + (conf or 0) * 100 + min(len(text), 400) / 40
                    if best is None or rank > best[0]:
                        best = (rank, text, conf, name, has_reg)
                    if has_reg and (conf or 0) >= 0.6:
                        break
                if best and best[4]:
                    break
            except ImportError:
                continue
            except Exception:
                failed = True
                continue
    if best is None:
        return "", None, engine_name, ("dependency_missing" if missing and not failed else "unavailable_or_failed")
    _, text, conf, name, _ = best
    return text, conf, name, ("completed" if text.strip() else "no_text_detected")

def _reference_lists(db: Session) -> tuple[list[str], list[str], list[str]]:
    rows = db.query(Product.registration_number, Product.brand, Product.name, Product.manufacturer).all()
    regs = [r[0] for r in rows if r[0]]
    brands = [x for r in rows for x in (r[1], r[2]) if x]
    makers = [r[3] for r in rows if r[3]]
    return regs, brands, makers

def _match_product(db: Session, fields: dict) -> Product | None:
    key = verify.norm_key(fields.get("registration_number"))
    if not key: return None
    for p in db.query(Product).filter(Product.registration_number.isnot(None)).all():
        if verify.norm_key(p.registration_number) == key:
            return p
    return None

def _parse_expiry(value: str | None) -> date | None:
    return verify.parse_date_text(value)

def _product_card(p: Product | None) -> dict | None:
    if not p: return None
    return {"id": p.id, "name": p.name, "brand": p.brand, "manufacturer": p.manufacturer, "category": p.category,
            "registration_number": p.registration_number, "status": p.status.value, "is_demo": bool(p.is_demo),
            "active_ingredients": p.active_ingredients}

@router.post("/scans", status_code=201)
async def create_scan(file: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    stored, original, _ = await _save_image(file, "scans")
    quality = verify.assess_image_quality(stored)
    regs, brands, makers = _reference_lists(db)
    text, confidence, engine, ocr_status = _run_ocr(stored, regs)
    qr = _run_qr(stored); barcodes = _run_barcode(stored)
    fields = verify.extract_fields(text + " " + " ".join(qr), regs, brands, makers)
    matched = _match_product(db, fields)
    scan = OCRScan(user_id=user.id, image_path=stored, original_filename=original,
        extracted_text=text[:20000], extracted_fields=fields, qr_payloads=qr + barcodes,
        ocr_engine=engine, ocr_status=ocr_status, average_confidence=confidence,
        matched_product_id=matched.id if matched else None, image_quality=quality)
    db.add(scan); db.commit(); db.refresh(scan)
    return _scan_payload(scan, matched)

def _scan_payload(scan: OCRScan, matched: Product | None) -> dict:
    return {
        "id": scan.id, "ocr_status": scan.ocr_status, "ocr_engine": scan.ocr_engine,
        "average_confidence": scan.average_confidence, "extracted_text": scan.extracted_text,
        "extracted_fields": scan.extracted_fields, "qr_payloads": scan.qr_payloads,
        "image_quality": scan.image_quality, "manually_corrected": bool(scan.manually_corrected),
        "matched_product": _product_card(matched),
        "message": "OCR output is a draft. Confirm extracted values manually before relying on them.",
        "message_bn": "ছবি থেকে পড়া তথ্য খসড়া মাত্র। নিজে প্যাকেটের সাথে মিলিয়ে নিন।",
    }

@router.get("/scans/mine")
def my_scans(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.query(OCRScan).filter_by(user_id=user.id).order_by(desc(OCRScan.created_at)).limit(100).all()
    out = []
    for s in rows:
        a = db.query(RiskAssessment).filter_by(scan_id=s.id).order_by(desc(RiskAssessment.created_at)).first()
        out.append({"id": s.id, "original_filename": s.original_filename, "ocr_status": s.ocr_status,
                    "matched_product_id": s.matched_product_id, "created_at": s.created_at.isoformat(),
                    "registration_number": (s.extracted_fields or {}).get("registration_number"),
                    "verdict": a.verdict if a else None, "title_bn": a.title_bn if a else None})
    return out

def _owned_scan(db: Session, scan_id: int, user: User) -> OCRScan:
    s = db.get(OCRScan, scan_id)
    if not s: raise HTTPException(404, "Scan not found")
    if s.user_id != user.id and user.role != Role.admin: raise HTTPException(403, "Not allowed")
    return s

@router.get("/scans/{scan_id}")
def scan_detail(scan_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = _owned_scan(db, scan_id, user)
    payload = _scan_payload(s, db.get(Product, s.matched_product_id) if s.matched_product_id else None)
    payload["matched_product_id"] = s.matched_product_id; payload["created_at"] = s.created_at.isoformat()
    return payload

@router.get("/scans/{scan_id}/image")
def scan_image(scan_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = _owned_scan(db, scan_id, user)
    path = Path(s.image_path)
    if not path.is_file(): raise HTTPException(404, "Image no longer available")
    return FileResponse(path, media_type="image/jpeg", filename=s.original_filename)

def _recent_report_count(db: Session, product_id: int | None) -> int:
    if not product_id: return 0
    since = datetime.utcnow() - timedelta(days=90)
    return db.query(Report).filter(Report.product_id == product_id, Report.created_at >= since,
                                   Report.status != "dismissed").count()

def _price_anomaly(db: Session, product: Product | None) -> tuple[bool, str | None]:
    if not product: return False, None
    latest = (db.query(PriceObservation).filter_by(product_id=product.id).order_by(desc(PriceObservation.observed_on)).first())
    if not latest: return False, None
    # Compare only like-for-like observations: same unit, market and district.
    observations = db.query(PriceObservation).filter(
        PriceObservation.product_id == product.id, PriceObservation.unit == latest.unit,
        PriceObservation.market_name == latest.market_name, PriceObservation.district == latest.district,
    ).order_by(desc(PriceObservation.observed_on)).limit(30).all()
    if len(observations) < 5: return False, None
    values = [x.amount_bdt for x in observations]
    baseline = median(values[1:]) if len(values) > 1 else 0
    if baseline > 0 and abs(latest.amount_bdt - baseline) / baseline > 0.30:
        return True, "price"
    return False, None

def _assess(db: Session, s: OCRScan) -> dict:
    fields = s.extracted_fields or {}
    product = db.get(Product, s.matched_product_id) if s.matched_product_id else None
    anomaly, _ = _price_anomaly(db, product)
    v = verify.judge(fields=fields, confidence=s.average_confidence, ocr_status=s.ocr_status, quality=s.image_quality,
                     product_found=bool(product), product_verified=bool(product and product.status == VerificationStatus.verified),
                     product_name=product.name if product else None, product_is_demo=bool(product and product.is_demo),
                     match_basis="registration" if product else None,
                     recent_reports=_recent_report_count(db, product.id if product else None), price_anomaly=anomaly)
    a = RiskAssessment(scan_id=s.id, score=v.score if v.score is not None else 0, level=v.level, reasons=v.reasons_en,
                       limitations=v.limitations_en, price_anomaly=v.price_anomaly, ruleset_version="rules-v2",
                       verdict=v.verdict, title_bn=v.title_bn, reasons_bn=v.reasons_bn,
                       limitations_bn=v.limitations_bn, advice_bn=v.advice_bn)
    db.add(a); db.commit(); db.refresh(a)
    return {"assessment_id": a.id, "verdict": v.verdict, "title_bn": v.title_bn,
            "score": v.score, "level": v.level,                       # score is None when the scan is unreadable
            "reasons": v.reasons_en, "limitations": v.limitations_en, "price_anomaly": v.price_anomaly,
            "reasons_bn": v.reasons_bn, "limitations_bn": v.limitations_bn, "advice_bn": v.advice_bn,
            "image_quality": s.image_quality, "extracted_fields": fields,
            "matched_product": _product_card(product),
            "report_count_90d": _recent_report_count(db, product.id if product else None)}

@router.post("/scans/{scan_id}/assess")
def assess_scan(scan_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _assess(db, _owned_scan(db, scan_id, user))

@router.post("/scans/{scan_id}/recheck")
def recheck_scan(scan_id: int, payload: dict, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """The farmer corrects what OCR read (or types the number when OCR failed); we re-match and re-assess."""
    s = _owned_scan(db, scan_id, user)
    fields = dict(s.extracted_fields or {})
    reg = str(payload.get("registration_number") or "").strip()[:60]
    if reg:
        fields["registration_number"] = reg.upper(); fields["registration_source"] = "manual"
    for key in ("batch_number", "expiry_text", "manufacture_date_text"):
        if key in payload:
            val = str(payload.get(key) or "").strip()[:40]
            fields[key] = val or None
    if not fields.get("registration_number"):
        raise HTTPException(422, "registration_number is required")
    s.extracted_fields = fields; s.manually_corrected = True
    matched = _match_product(db, fields)
    s.matched_product_id = matched.id if matched else None
    db.commit()
    return {"scan": _scan_payload(s, matched), "assessment": _assess(db, s)}

@router.post("/check-number")
def check_number(payload: dict, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Stateless lookup by typed registration number (no photo)."""
    reg = str(payload.get("registration_number") or "").strip()[:60]
    if len(verify.norm_key(reg)) < 3: raise HTTPException(422, "registration_number is required")
    fields = {"registration_number": reg.upper(), "registration_source": "manual",
              "expiry_text": (str(payload.get("expiry_text") or "").strip()[:40] or None)}
    product = _match_product(db, fields)
    v = verify.judge(fields=fields, confidence=None, ocr_status="completed", quality=None, product_found=bool(product),
                     product_verified=bool(product and product.status == VerificationStatus.verified),
                     product_is_demo=bool(product and product.is_demo), match_basis="registration" if product else None,
                     recent_reports=_recent_report_count(db, product.id if product else None))
    return {"verdict": v.verdict, "title_bn": v.title_bn, "score": v.score, "level": v.level,
            "reasons_bn": v.reasons_bn, "limitations_bn": v.limitations_bn, "advice_bn": v.advice_bn,
            "matched_product": _product_card(product)}

@router.post("/scans/{scan_id}/feedback", status_code=201)
def scan_feedback(scan_id: int, payload: dict, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = _owned_scan(db, scan_id, user)
    if "is_correct" not in payload or not isinstance(payload["is_correct"], bool):
        raise HTTPException(422, "is_correct (true/false) is required")
    last = db.query(RiskAssessment).filter_by(scan_id=s.id).order_by(desc(RiskAssessment.created_at)).first()
    fb = ScanFeedback(scan_id=s.id, assessment_id=last.id if last else None, user_id=user.id,
                      verdict_shown=last.verdict if last else None, is_correct=payload["is_correct"],
                      note=(str(payload.get("note") or "").strip()[:1000] or None))
    db.add(fb); db.commit()
    return {"id": fb.id, "message_bn": "ধন্যবাদ, আপনার মতামত সংরক্ষিত হয়েছে।"}

@router.get("/scans/{scan_id}/assessments")
def scan_assessments(scan_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = _owned_scan(db, scan_id, user)
    rows = db.query(RiskAssessment).filter_by(scan_id=scan_id).order_by(desc(RiskAssessment.created_at)).all()
    return [{"id":x.id,"score":x.score,"level":x.level,"verdict":x.verdict,"title_bn":x.title_bn,"reasons":x.reasons,"reasons_bn":x.reasons_bn,"limitations":x.limitations,"limitations_bn":x.limitations_bn,"created_at":x.created_at.isoformat()} for x in rows]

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
                    location=location, district=(district or "").strip() or None,
                    upazila=(upazila or "").strip() or None, status="submitted")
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
    out = []
    for r in rows:
        reporter = db.get(User, r.user_id)
        attachments = db.query(ReportAttachment).filter_by(report_id=r.id).order_by(ReportAttachment.created_at.asc()).all()
        out.append({"id":r.id,"user_id":r.user_id,"reporter":reporter.full_name if reporter else "Unknown",
            "product_id":r.product_id,"description":r.description,"location":r.location,
            "district":r.district,"upazila":r.upazila,"status":r.status,"created_at":r.created_at.isoformat(),
            "attachments":[{"id":a.id,"filename":a.original_filename,"content_type":a.content_type,
                "url":f"/agritrust/community/reports/{r.id}/attachments/{a.id}"} for a in attachments]})
    return out

@router.get("/community/reports/{report_id}/attachments/{attachment_id}")
def community_report_attachment(report_id: int, attachment_id: int,
        user: User = Depends(current_user), db: Session = Depends(get_db)):
    report = db.get(Report, report_id)
    if not report: raise HTTPException(404, "Report not found")
    if report.user_id != user.id and user.role != Role.admin:
        raise HTTPException(403, "Not allowed")
    attachment = db.query(ReportAttachment).filter_by(id=attachment_id, report_id=report_id).first()
    if not attachment: raise HTTPException(404, "Attachment not found")
    root = Path(settings.upload_dir).resolve()
    path = Path(attachment.file_path).resolve()
    if root not in path.parents or not path.is_file():
        raise HTTPException(404, "Attachment no longer available")
    return FileResponse(path, media_type=attachment.content_type, filename=attachment.original_filename)

@router.get("/admin/community/reports/{report_id}/history")
def admin_community_report_history(report_id: int, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    if not db.get(Report, report_id): raise HTTPException(404, "Report not found")
    rows = db.query(ReportReviewEvent).filter_by(report_id=report_id).order_by(ReportReviewEvent.created_at.asc()).all()
    return [{"id":e.id,"admin":(db.get(User,e.admin_id).full_name if db.get(User,e.admin_id) else "Admin"),
        "old_status":e.old_status,"new_status":e.new_status,"note":e.note,"created_at":e.created_at.isoformat()} for e in rows]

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
    district = str(payload.get("district") or "").strip() or None
    upazila = str(payload.get("upazila") or "").strip() or None
    if district and len(district) > 100: raise HTTPException(422, "District is too long")
    if upazila and len(upazila) > 100: raise HTTPException(422, "Upazila is too long")
    a = FarmerAlert(title=title, body=body, severity=severity,
        district=district, upazila=upazila,
        created_by=user.id, is_active=True)
    db.add(a); db.commit(); db.refresh(a)
    return {"id":a.id,"severity":a.severity}

@router.get("/admin/alerts")
def admin_list_alerts(user: User = Depends(admin_user), db: Session = Depends(get_db)):
    rows = db.query(FarmerAlert).order_by(desc(FarmerAlert.created_at)).limit(500).all()
    return [{"id":a.id,"title":a.title,"body":a.body,"severity":a.severity,
        "district":a.district,"upazila":a.upazila,"is_active":a.is_active,
        "created_at":a.created_at.isoformat()} for a in rows]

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
        "auth":"growthtwin (Supabase)",
        "environment":settings.environment,
        "note":"Readiness counters are operational indicators, not a security certification."
    }


# ---------------------------------------------------------------- community signals
def _report_groups(db: Session, days: int, district: str | None = None):
    since = datetime.utcnow() - timedelta(days=days)
    q = db.query(Report).filter(Report.created_at >= since, Report.product_id.isnot(None), Report.status != "dismissed")
    if district:
        q = q.filter(Report.district.ilike(district))
    groups: dict[tuple[int, str], int] = {}
    for r in q.all():
        groups[(r.product_id, (r.district or "").strip().lower())] = groups.get((r.product_id, (r.district or "").strip().lower()), 0) + 1
    return groups

@router.get("/area-signals")
def area_signals(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Products with repeated reports in the farmer's own district (last 60 days). A signal, never a finding."""
    profile = db.query(FarmerProfile).filter_by(user_id=user.id).first()
    district = (profile.district or "").strip() if profile else ""
    if not district:
        return {"district": None, "signals": [], "note_bn": "এলাকাভিত্তিক সংকেত দেখতে প্রোফাইলে আপনার জেলা দিন।"}
    out = []
    for (pid, _), n in _report_groups(db, 60, district).items():
        if n < 2: continue
        p = db.get(Product, pid)
        if p: out.append({"product_id": pid, "product_name": p.name, "reports": n})
    out.sort(key=lambda x: -x["reports"])
    return {"district": district, "signals": out[:10],
            "note_bn": "এগুলো কৃষকদের অভিযোগের সংখ্যা। প্রমাণিত নকল পণ্যের তালিকা নয়।"}

@router.get("/admin/alerts/suggestions")
def alert_suggestions(min_reports: int = Query(3, ge=2, le=50), user: User = Depends(admin_user), db: Session = Depends(get_db)):
    """Draft area alerts when the same product is reported repeatedly in one district (last 30 days)."""
    active = db.query(FarmerAlert).filter_by(is_active=True).all()
    out = []
    for (pid, dist), n in _report_groups(db, 30).items():
        if n < min_reports or not dist: continue
        p = db.get(Product, pid)
        if not p: continue
        if any(a.district and a.district.lower() == dist and p.name.lower() in (a.title + " " + a.body).lower() for a in active):
            continue
        out.append({"product_id": pid, "product_name": p.name, "district": dist, "reports": n, "severity": "warning" if n < 6 else "urgent",
                    "draft_title": f"{p.name}: {dist} এলাকায় একাধিক অভিযোগ",
                    "draft_body": f"গত ৩০ দিনে {dist} জেলায় '{p.name}' নিয়ে {verify.normalize_bn(n)}টি অভিযোগ এসেছে। কেনার আগে নিবন্ধন নম্বর ও মেয়াদ মিলিয়ে নিন। এটি যাচাই চলমান অভিযোগ, প্রমাণিত নকল নয়।"})
    out.sort(key=lambda x: -x["reports"])
    return out

@router.get("/admin/scan-feedback/summary")
def feedback_summary(user: User = Depends(admin_user), db: Session = Depends(get_db)):
    rows = db.query(ScanFeedback).all()
    by: dict[str, dict] = {}
    for f in rows:
        d = by.setdefault(f.verdict_shown or "unknown", {"correct": 0, "wrong": 0})
        d["correct" if f.is_correct else "wrong"] += 1
    total = len(rows); ok = sum(1 for f in rows if f.is_correct)
    return {"total": total, "agreement_rate": round(ok / total, 3) if total else None, "by_verdict": by}
