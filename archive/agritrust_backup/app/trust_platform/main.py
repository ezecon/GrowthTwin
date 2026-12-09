from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import or_, func
from .config import settings
from .database import get_db
from .models import User, FarmerProfile, Product, Evidence, Report, Role, VerificationStatus
from .schemas import RegisterIn, LoginIn, ProfileIn, ProductIn, ProductUpdate, EvidenceIn, ReportIn
from .security import hash_password, verify_password, create_access_token
from .deps import current_user, admin_user

app = FastAPI(title=settings.app_name, version="1.0.0", description="Evidence-led agricultural input trust platform")


@app.on_event("startup")
def initialize_trust_storage():
    from pathlib import Path
    from .database import Base, engine
    Path("data").mkdir(exist_ok=True)
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)

@app.get("/health")
def health():
    return {"status": "ok", "service": settings.app_name}

@app.post("/api/v1/auth/register", status_code=201)
def register(data: RegisterIn, db: Session = Depends(get_db)):
    email = data.email.lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(409, "Email already registered")
    user = User(full_name=data.full_name.strip(), email=email, phone=data.phone, password_hash=hash_password(data.password), preferred_language=data.preferred_language if data.preferred_language in ["bn","en"] else "bn", role=Role.farmer)
    db.add(user); db.flush()
    db.add(FarmerProfile(user_id=user.id)); db.commit(); db.refresh(user)
    return {"id": user.id, "full_name": user.full_name, "email": user.email, "role": user.role.value}

@app.post("/api/v1/auth/login")
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email.lower()).first()
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "Incorrect email or password")
    if not user.is_active:
        raise HTTPException(403, "Account disabled")
    return {"access_token": create_access_token(str(user.id)), "token_type": "bearer", "user": {"id": user.id, "full_name": user.full_name, "email": user.email, "role": user.role.value, "preferred_language": user.preferred_language}}

@app.get("/api/v1/auth/me")
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    profile = db.query(FarmerProfile).filter_by(user_id=user.id).first()
    return {"id":user.id,"full_name":user.full_name,"email":user.email,"phone":user.phone,"role":user.role.value,"preferred_language":user.preferred_language,"is_active":user.is_active,"profile":profile.__dict__ if profile else None}

@app.patch("/api/v1/farmer/profile")
def update_profile(data: ProfileIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    profile = db.query(FarmerProfile).filter_by(user_id=user.id).first()
    if not profile:
        profile = FarmerProfile(user_id=user.id); db.add(profile)
    for key, value in data.model_dump().items(): setattr(profile, key, value)
    db.commit(); db.refresh(profile)
    return {"message":"Profile updated","profile":{"district":profile.district,"upazila":profile.upazila,"village":profile.village,"farm_size_acres":profile.farm_size_acres,"crops":profile.crops}}

@app.get("/api/v1/dashboard")
def dashboard(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return {"products":db.query(Product).count(),"verified":db.query(Product).filter_by(status=VerificationStatus.verified).count(),"under_review":db.query(Product).filter_by(status=VerificationStatus.under_review).count(),"reports":db.query(Report).filter_by(user_id=user.id).count(),"role":user.role.value}

@app.get("/api/v1/products")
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
    return {"id":p.id,"name":p.name,"category":p.category,"brand":p.brand,"manufacturer":p.manufacturer,"registration_number":p.registration_number,"active_ingredients":p.active_ingredients,"usage_notes":p.usage_notes,"expiry_guidance":p.expiry_guidance,"status":p.status.value,"verification_notes":p.verification_notes,"evidence_count":len(p.evidence)}

@app.get("/api/v1/products/{product_id}")
def product_detail(product_id: int, db: Session = Depends(get_db)):
    p = db.query(Product).options(joinedload(Product.evidence)).filter_by(id=product_id).first()
    if not p: raise HTTPException(404, "Product not found")
    data = product_dict(p)
    data["evidence"] = [{"id":e.id,"source_name":e.source_name,"source_type":e.source_type,"reference_url":e.reference_url,"document_reference":e.document_reference,"notes":e.notes,"reviewed":e.reviewed} for e in p.evidence]
    return data

@app.post("/api/v1/products", status_code=201)
def create_product(data: ProductIn, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    p = Product(**data.model_dump(), created_by=user.id)
    db.add(p); db.commit(); db.refresh(p)
    return product_dict(p)

@app.patch("/api/v1/products/{product_id}")
def update_product(product_id: int, data: ProductUpdate, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    p = db.get(Product, product_id)
    if not p: raise HTTPException(404, "Product not found")
    for key,value in data.model_dump().items(): setattr(p,key,value)
    db.commit(); db.refresh(p)
    return product_dict(p)

@app.post("/api/v1/products/{product_id}/evidence", status_code=201)
def add_evidence(product_id: int, data: EvidenceIn, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    if not db.get(Product, product_id): raise HTTPException(404, "Product not found")
    e = Evidence(product_id=product_id, created_by=user.id, **data.model_dump())
    db.add(e); db.commit(); db.refresh(e)
    return {"id":e.id,"message":"Evidence reference recorded"}

@app.post("/api/v1/reports", status_code=201)
def submit_report(data: ReportIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if data.product_id and not db.get(Product, data.product_id): raise HTTPException(404,"Product not found")
    report = Report(user_id=user.id, **data.model_dump())
    db.add(report); db.commit(); db.refresh(report)
    return {"id":report.id,"status":report.status,"message":"Report submitted"}

@app.get("/api/v1/reports/mine")
def my_reports(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.query(Report).filter_by(user_id=user.id).order_by(Report.created_at.desc()).all()
    return [{"id":r.id,"product_id":r.product_id,"description":r.description,"location":r.location,"status":r.status,"created_at":r.created_at.isoformat()} for r in rows]

@app.get("/api/v1/admin/summary")
def admin_summary(user: User = Depends(admin_user), db: Session = Depends(get_db)):
    return {"users":db.query(User).count(),"products":db.query(Product).count(),"reports":db.query(Report).count(),"unreviewed_evidence":db.query(Evidence).filter_by(reviewed=False).count()}

@app.get("/api/v1/admin/users")
def admin_users(user: User = Depends(admin_user), db: Session = Depends(get_db)):
    return [{"id":u.id,"full_name":u.full_name,"email":u.email,"role":u.role.value,"is_active":u.is_active} for u in db.query(User).order_by(User.id.desc()).limit(300).all()]

@app.patch("/api/v1/admin/users/{user_id}/active")
def set_user_active(user_id: int, active: bool, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    target = db.get(User,user_id)
    if not target: raise HTTPException(404,"User not found")
    if target.id == user.id and not active: raise HTTPException(400,"You cannot deactivate your own account")
    target.is_active = active; db.commit()
    return {"id":target.id,"is_active":target.is_active}

@app.get("/api/v1/admin/reports")
def admin_reports(user: User = Depends(admin_user), db: Session = Depends(get_db)):
    rows = db.query(Report).order_by(Report.created_at.desc()).limit(300).all()
    return [{"id":r.id,"user_id":r.user_id,"product_id":r.product_id,"description":r.description,"location":r.location,"status":r.status} for r in rows]

@app.patch("/api/v1/admin/reports/{report_id}")
def review_report(report_id: int, status: str, user: User = Depends(admin_user), db: Session = Depends(get_db)):
    if status not in ["submitted","investigating","resolved","dismissed"]: raise HTTPException(400,"Invalid report status")
    r = db.get(Report,report_id)
    if not r: raise HTTPException(404,"Report not found")
    r.status=status; db.commit()
    return {"id":r.id,"status":r.status}

@app.post("/api/v1/admin/bootstrap")
def bootstrap_admin(email: str, secret: str, db: Session = Depends(get_db)):
    # One-time bootstrap: only works when no administrator exists; secret must match configured SECRET_KEY.
    from .config import settings
    if secret != settings.secret_key: raise HTTPException(403,"Invalid bootstrap secret")
    if db.query(User).filter_by(role=Role.admin).first(): raise HTTPException(409,"An administrator already exists")
    user = db.query(User).filter_by(email=email.lower()).first()
    if not user: raise HTTPException(404,"Register this email as a farmer first")
    user.role=Role.admin; db.commit()
    return {"message":"Administrator role granted","email":user.email}


# Phase 2 data intelligence API
from .data_intelligence import router as data_intelligence_router
app.include_router(data_intelligence_router)

from .advanced_platform import router as advanced_platform_router
app.include_router(advanced_platform_router)
