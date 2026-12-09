from datetime import datetime
import json
from io import StringIO
import csv, re, hashlib
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_, func
from .database import get_db
from .deps import admin_user
from .models import User, Product, VerificationStatus, DataSource, ProductSourceLink, ImportBatch

router = APIRouter(tags=["data-intelligence"])

def clean(value):
    return (value or "").strip()

def normalize_reg(value):
    return re.sub(r"[^A-Z0-9]", "", clean(value).upper())

def product_payload(p):
    return {
        "id": p.id, "name": p.name, "category": p.category, "brand": p.brand,
        "manufacturer": p.manufacturer, "registration_number": p.registration_number,
        "active_ingredients": p.active_ingredients, "status": p.status.value,
        "verification_notes": p.verification_notes, "is_demo": bool(p.is_demo)
    }

@router.get("/data/sources")
def list_sources(db: Session = Depends(get_db)):
    rows = db.query(DataSource).order_by(DataSource.name.asc()).all()
    return [{
        "id": s.id, "name": s.name, "authority": s.authority, "category": s.category,
        "source_type": s.source_type, "url": s.url, "access_method": s.access_method,
        "refresh_frequency": s.refresh_frequency, "last_checked_at": s.last_checked_at.isoformat() if s.last_checked_at else None,
        "status": s.status, "notes": s.notes
    } for s in rows]

@router.post("/admin/data/sources", status_code=201)
def create_source(payload: dict, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    required = ["name", "authority", "category", "source_type", "url"]
    missing = [k for k in required if not clean(payload.get(k))]
    if missing:
        raise HTTPException(422, f"Missing required fields: {', '.join(missing)}")
    if payload["category"] not in ["seed", "fertilizer", "pesticide", "multi-category", "other"]:
        raise HTTPException(422, "Invalid source category")
    s = DataSource(
        name=clean(payload["name"]), authority=clean(payload["authority"]),
        category=payload["category"], source_type=clean(payload["source_type"]),
        url=clean(payload["url"]), access_method=clean(payload.get("access_method")) or "manual",
        refresh_frequency=clean(payload.get("refresh_frequency")) or "manual",
        status="active", notes=clean(payload.get("notes")) or None
    )
    db.add(s); db.commit(); db.refresh(s)
    return {"id": s.id, "name": s.name, "status": s.status}

@router.patch("/admin/data/sources/{source_id}")
def update_source(source_id: int, payload: dict, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    s = db.get(DataSource, source_id)
    if not s: raise HTTPException(404, "Source not found")
    allowed = {"name","authority","category","source_type","url","access_method","refresh_frequency","status","notes"}
    for k,v in payload.items():
        if k in allowed: setattr(s, k, clean(v) if isinstance(v, str) else v)
    db.commit()
    return {"id": s.id, "status": s.status}

@router.get("/data/search")
def data_search(q: str = "", category: str | None = None, manufacturer: str | None = None,
                registration_number: str | None = None, limit: int = Query(50, ge=1, le=200),
                db: Session = Depends(get_db)):
    query = db.query(Product)
    if q:
        term = f"%{q.strip()}%"
        query = query.filter(or_(Product.name.ilike(term), Product.brand.ilike(term),
                                 Product.manufacturer.ilike(term), Product.registration_number.ilike(term)))
    if category: query = query.filter(Product.category == category)
    if manufacturer: query = query.filter(Product.manufacturer.ilike(f"%{manufacturer.strip()}%"))
    if registration_number:
        query = query.filter(Product.registration_number.ilike(f"%{registration_number.strip()}%"))
    rows = query.order_by(Product.name.asc()).limit(limit).all()
    return [product_payload(p) for p in rows]

@router.post("/admin/data/import-csv", status_code=201)
async def import_csv(source_id: int = Form(...), file: UploadFile = File(...),
                    user: User = Depends(admin_user), db: Session = Depends(get_db)):
    source = db.get(DataSource, source_id)
    if not source: raise HTTPException(404, "Data source not found")
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(400, "Only CSV files are accepted")
    raw = await file.read()
    if len(raw) > 10 * 1024 * 1024:
        raise HTTPException(413, "CSV file exceeds 10 MB")
    try:
        text = raw.decode("utf-8-sig")
        reader = csv.DictReader(StringIO(text))
    except Exception:
        raise HTTPException(400, "Could not read UTF-8 CSV")
    if not reader.fieldnames:
        raise HTTPException(400, "CSV must include a header row")
    aliases = {
        "name": ["name","product_name","trade_name","brand_name","brand","trade name","brand name"],
        "category": ["category","product_category","type"],
        "brand": ["brand","brand_name","trade_name","trade name"],
        "manufacturer": ["manufacturer","company","registration_holder","company_name","name of registration holder"],
        "registration_number": ["registration_number","registration no","registration_no","reg_no","registration number","reg"],
        "active_ingredients": ["active_ingredients","generic_name","composition","generic name","ingredients"],
    }
    normalized_headers = {re.sub(r"[^a-z0-9]", "", h.lower()): h for h in reader.fieldnames}
    mapping = {}
    for target, choices in aliases.items():
        for choice in choices:
            key = re.sub(r"[^a-z0-9]", "", choice.lower())
            if key in normalized_headers:
                mapping[target] = normalized_headers[key]; break
    if "name" not in mapping and "brand" not in mapping:
        raise HTTPException(422, "CSV needs a product name or brand/trade name column")
    batch = ImportBatch(source_id=source.id, filename=file.filename, file_sha256=hashlib.sha256(raw).hexdigest(),
                        imported_by=user.id, status="processing", total_rows=0, created_rows=0,
                        duplicate_rows=0, rejected_rows=0, error_report="")
    db.add(batch); db.flush()
    created = duplicates = rejected = 0
    errors = []
    for line_no, row in enumerate(reader, start=2):
        batch.total_rows += 1
        name = clean(row.get(mapping.get("name","")) if mapping.get("name") else "") or clean(row.get(mapping.get("brand","")) if mapping.get("brand") else "")
        category = clean(row.get(mapping.get("category","")) if mapping.get("category") else "") or source.category
        if category == "multi-category": category = "other"
        if category not in ["seed","fertilizer","pesticide","other"]:
            rejected += 1; errors.append(f"Row {line_no}: invalid/missing category '{category}'"); continue
        reg = clean(row.get(mapping.get("registration_number","")) if mapping.get("registration_number") else "")
        brand = clean(row.get(mapping.get("brand","")) if mapping.get("brand") else "") or name
        manufacturer = clean(row.get(mapping.get("manufacturer","")) if mapping.get("manufacturer") else "")
        ingredients = clean(row.get(mapping.get("active_ingredients","")) if mapping.get("active_ingredients") else "")
        existing = None
        if reg:
            existing = db.query(Product).filter(Product.category == category,
                func.upper(func.replace(func.replace(Product.registration_number, "-", ""), " ", "")) == normalize_reg(reg)).first()
        if not existing:
            existing = db.query(Product).filter(Product.category == category, func.lower(Product.name) == name.lower(),
                func.lower(func.coalesce(Product.manufacturer, "")) == manufacturer.lower()).first()
        if existing:
            duplicates += 1
            product = existing
            # Fill empty fields only; never overwrite an existing reviewed value from an import.
            for field, value in [("brand",brand),("manufacturer",manufacturer),("registration_number",reg),("active_ingredients",ingredients)]:
                if value and not getattr(product, field): setattr(product, field, value)
        else:
            product = Product(name=name, category=category, brand=brand or None,
                manufacturer=manufacturer or None, registration_number=reg or None,
                active_ingredients=ingredients or None, status=VerificationStatus.unverified,
                verification_notes="Imported record; requires source review.")
            db.add(product); db.flush(); created += 1
        link = db.query(ProductSourceLink).filter_by(product_id=product.id, source_id=source.id, batch_id=batch.id).first()
        if not link:
            db.add(ProductSourceLink(product_id=product.id, source_id=source.id, batch_id=batch.id,
                source_record_reference=reg or f"csv-row-{line_no}", retrieved_at=datetime.utcnow(),
                review_status="pending", raw_record=json_safe(row)))
    batch.created_rows = created; batch.duplicate_rows = duplicates; batch.rejected_rows = rejected
    batch.status = "completed_with_errors" if rejected else "completed"
    batch.error_report = "\n".join(errors[:500])
    source.last_checked_at = datetime.utcnow()
    db.commit()
    return {"batch_id":batch.id,"filename":batch.filename,"total_rows":batch.total_rows,
            "created_rows":created,"duplicate_rows":duplicates,"rejected_rows":rejected,
            "status":batch.status,"errors":errors[:100],
            "note":"Imported products remain unverified until an administrator reviews authoritative evidence."}

def json_safe(row):
    return {str(k): clean(v) for k,v in row.items()}

@router.get("/admin/data/import-batches")
def import_batches(user: User = Depends(admin_user), db: Session = Depends(get_db)):
    rows = db.query(ImportBatch).order_by(ImportBatch.created_at.desc()).limit(100).all()
    return [{"id":b.id,"source_id":b.source_id,"filename":b.filename,"status":b.status,
             "total_rows":b.total_rows,"created_rows":b.created_rows,"duplicate_rows":b.duplicate_rows,
             "rejected_rows":b.rejected_rows,"created_at":b.created_at.isoformat(),
             "errors":b.error_report.splitlines()[:30] if b.error_report else []} for b in rows]

@router.get("/admin/data/review-queue")
def review_queue(user: User = Depends(admin_user), db: Session = Depends(get_db)):
    rows = db.query(ProductSourceLink).filter_by(review_status="pending").order_by(ProductSourceLink.id.asc()).limit(300).all()
    return [{"link_id":x.id,"product":product_payload(x.product),"source":{"id":x.source.id,"name":x.source.name,"authority":x.source.authority,"url":x.source.url},
             "source_record_reference":x.source_record_reference,"retrieved_at":x.retrieved_at.isoformat()} for x in rows]

@router.patch("/admin/data/review/{link_id}")
def review_imported_record(link_id: int, decision: str = Query(...), notes: str = "",
                           user: User = Depends(admin_user), db: Session = Depends(get_db)):
    if decision not in ["accepted","rejected","needs_correction"]:
        raise HTTPException(422, "decision must be accepted, rejected, or needs_correction")
    link = db.get(ProductSourceLink, link_id)
    if not link: raise HTTPException(404, "Imported source record not found")
    link.review_status = decision; link.reviewed_by = user.id; link.reviewed_at = datetime.utcnow(); link.review_notes = notes[:2000] or None
    if decision == "accepted":
        # Acceptance means the imported record was reviewed against this source, not that a physical package is authentic.
        link.product.verification_notes = "Source record reviewed by administrator. This does not authenticate an individual package."
    db.commit()
    return {"link_id":link.id,"review_status":link.review_status,"product_id":link.product_id}

@router.get("/admin/data/quality")
def data_quality(user: User = Depends(admin_user), db: Session = Depends(get_db)):
    products = db.query(Product).all()
    total = len(products)
    missing_reg = sum(1 for p in products if not p.registration_number)
    missing_manufacturer = sum(1 for p in products if not p.manufacturer)
    no_source = sum(1 for p in products if not p.source_links)
    pending = db.query(ProductSourceLink).filter_by(review_status="pending").count()
    return {"total_products":total,"missing_registration_number":missing_reg,
            "missing_manufacturer":missing_manufacturer,"products_without_source":no_source,
            "pending_source_reviews":pending,
            "completeness_percent":round(100*(total*3-missing_reg-missing_manufacturer-no_source)/(total*3),1) if total else 0}
