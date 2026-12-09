"""Section 5 "AgriTrust" (কৃষি-উপকরণ যাচাই): evidence-led checking of seeds, fertilizers and pesticides.

Mounted at /agritrust. Login comes from GrowthTwin (see deps.py). Scans/OCR, risk triage, community reports and alerts
live in advanced_platform.py; CSV/data-source import in data_intelligence.py.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from .advanced_platform import router as scans_router
from .data_intelligence import router as data_router
from .database import get_db
from .deps import admin_user, current_user
from .models import Evidence, FarmerProfile, Product, Report, Role, User, VerificationStatus
from .schemas import EvidenceIn, ProductIn, ProductUpdate, ProfileIn, ReportIn

router = APIRouter(prefix="/agritrust", tags=["AgriTrust"])


@router.get("/health")
def health():
    return {"status": "ok", "service": "agritrust"}


@router.get("/me")
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.query(FarmerProfile).filter_by(user_id=user.id).first()
    return {"id": user.id, "role": user.role.value, "profile": {
        "district": p.district, "upazila": p.upazila, "village": p.village,
        "farm_size_acres": p.farm_size_acres, "crops": p.crops} if p else None}


@router.patch("/farmer/profile")
def update_profile(data: ProfileIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    profile = db.query(FarmerProfile).filter_by(user_id=user.id).first()
    if not profile:
        profile = FarmerProfile(user_id=user.id)
        db.add(profile)
    for key, value in data.model_dump().items():
        setattr(profile, key, value)
    db.commit(); db.refresh(profile)
    return {"message": "Profile updated", "profile": {"district": profile.district, "upazila": profile.upazila,
            "village": profile.village, "farm_size_acres": profile.farm_size_acres, "crops": profile.crops}}


@router.get("/dashboard")
def dashboard(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return {"products":db.query(Product).count(),"verified":db.query(Product).filter_by(status=VerificationStatus.verified).count(),"under_review":db.query(Product).filter_by(status=VerificationStatus.under_review).count(),"reports":db.query(Report).filter_by(user_id=user.id).count(),"role":user.role.value}

@router.get("/products")
def list_products(q: str | None = None, category: str | None = None, status: str | None = None, limit: int = Query(100, ge=1, le=200), db: Session = Depends(get_db)):
    query = db.query(Product)
    if q: query = query.filter(or_(Product.name.ilike(f"%{q}%"), Product.brand.ilike(f"%{q}%"), Product.registration_number.ilike(f"%{q}%")))
    if category: query = query.filter(Product.category == category)
    if status:
        try: query = query.filter(Product.status == VerificationStatus(status))
        except ValueError: raise HTTPException(400, "Invalid status filter")
    rows = query.order_by(Product.created_at.desc()).limit(limit).all()
    return [product_dict(p) for p in rows]

def product_dict(p):
    return {"id":p.id,"name":p.name,"category":p.category,"brand":p.brand,"manufacturer":p.manufacturer,"registration_number":p.registration_number,"active_ingredients":p.active_ingredients,"usage_notes":p.usage_notes,"expiry_guidance":p.expiry_guidance,"status":p.status.value,"verification_notes":p.verification_notes,"is_demo":bool(p.is_demo),"evidence_count":len(p.evidence)}

@router.get("/products/{product_id}")
def product_detail(product_id: int, db: Session = Depends(get_db)):
    p = db.query(Product).options(joinedload(Product.evidence)).filter_by(id=product_id).first()
    if not p: raise HTTPException(404, "Product not found")
    data = product_dict(p)
    data["evidence"] = [{"id":e.id,"source_name":e.source_name,"source_type":e.source_type,"reference_url":e.reference_url,"document_reference":e.document_reference,"notes":e.notes,"reviewed":e.reviewed} for e in p.evidence]
    return data

@router.post("/products", status_code=201)
def create_product(data: ProductIn, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    p = Product(**data.model_dump(), created_by=user.id)
    db.add(p); db.commit(); db.refresh(p)
    return product_dict(p)

@router.patch("/products/{product_id}")
def update_product(product_id: int, data: ProductUpdate, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    p = db.get(Product, product_id)
    if not p: raise HTTPException(404, "Product not found")
    for key,value in data.model_dump().items(): setattr(p,key,value)
    db.commit(); db.refresh(p)
    return product_dict(p)

@router.post("/products/{product_id}/evidence", status_code=201)
def add_evidence(product_id: int, data: EvidenceIn, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    if not db.get(Product, product_id): raise HTTPException(404, "Product not found")
    e = Evidence(product_id=product_id, created_by=user.id, **data.model_dump())
    db.add(e); db.commit(); db.refresh(e)
    return {"id":e.id,"message":"Evidence reference recorded"}

@router.post("/reports", status_code=201)
def submit_report(data: ReportIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if data.product_id and not db.get(Product, data.product_id): raise HTTPException(404,"Product not found")
    report = Report(user_id=user.id, **data.model_dump())
    db.add(report); db.commit(); db.refresh(report)
    return {"id":report.id,"status":report.status,"message":"Report submitted"}

@router.get("/reports/mine")
def my_reports(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.query(Report).filter_by(user_id=user.id).order_by(Report.created_at.desc()).all()
    return [{"id":r.id,"product_id":r.product_id,"description":r.description,"location":r.location,"status":r.status,"created_at":r.created_at.isoformat()} for r in rows]

@router.get("/admin/summary")
def admin_summary(user: User = Depends(admin_user), db: Session = Depends(get_db)):
    return {"users":db.query(User).count(),"products":db.query(Product).count(),"reports":db.query(Report).count(),"unreviewed_evidence":db.query(Evidence).filter_by(reviewed=False).count()}

@router.get("/admin/users")
def admin_users(user: User = Depends(admin_user), db: Session = Depends(get_db)):
    return [{"id":u.id,"full_name":u.full_name,"email":u.email,"role":u.role.value,"is_active":u.is_active} for u in db.query(User).order_by(User.id.desc()).limit(300).all()]

@router.patch("/admin/users/{user_id}/active")
def set_user_active(user_id: int, active: bool, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    target = db.get(User,user_id)
    if not target: raise HTTPException(404,"User not found")
    if target.id == user.id and not active: raise HTTPException(400,"You cannot deactivate your own account")
    target.is_active = active; db.commit()
    return {"id":target.id,"is_active":target.is_active}

@router.get("/admin/reports")
def admin_reports(user: User = Depends(admin_user), db: Session = Depends(get_db)):
    rows = db.query(Report).order_by(Report.created_at.desc()).limit(300).all()
    return [{"id":r.id,"user_id":r.user_id,"product_id":r.product_id,"description":r.description,"location":r.location,"status":r.status} for r in rows]

@router.patch("/admin/reports/{report_id}")
def review_report(report_id: int, status: str, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    if status not in ["submitted","investigating","resolved","dismissed"]: raise HTTPException(400,"Invalid report status")
    r = db.get(Report,report_id)
    if not r: raise HTTPException(404,"Report not found")
    r.status=status; db.commit()
    return {"id":r.id,"status":r.status}



router.include_router(scans_router)
router.include_router(data_router)
