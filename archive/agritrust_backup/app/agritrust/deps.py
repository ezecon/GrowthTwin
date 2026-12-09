"""Bridge between GrowthTwin's login (Supabase) and AgriTrust's local tables.

AgriTrust no longer has its own passwords or JWTs. Each GrowthTwin user is mapped to one local AgriTrust row
(created on first use) so scans, reports and alerts keep their foreign keys. GrowthTwin admins are AgriTrust admins;
every other GrowthTwin role (farmer, expert) is an AgriTrust farmer.
"""
from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from ..core.auth import User as GTUser, current_user as gt_current_user
from .database import get_db
from .models import FarmerProfile, Role, User

_NO_PASSWORD = "!"  # not a valid hash: password login is impossible for bridged rows


def _key(gt: GTUser) -> str:
    return f"gt-{gt.id}@growthtwin.local"


def current_user(gt: GTUser = Depends(gt_current_user), db: Session = Depends(get_db)) -> User:
    role = Role.admin if gt.role == "admin" else Role.farmer
    user = db.query(User).filter(User.email == _key(gt)).first()
    if user is None:
        user = User(full_name=(gt.name or gt.email or "GrowthTwin user")[:120], email=_key(gt), phone=None,
                    password_hash=_NO_PASSWORD, role=role, preferred_language="bn")
        db.add(user)
        db.flush()
        db.add(FarmerProfile(user_id=user.id))
        db.commit()
        db.refresh(user)
    elif user.role != role:
        user.role = role  # follow role changes made in GrowthTwin
        db.commit()
    if not user.is_active:
        raise HTTPException(403, "Account disabled")
    return user


def admin_user(user: User = Depends(current_user)) -> User:
    if user.role != Role.admin:
        raise HTTPException(status_code=403, detail="Administrator access required")
    return user
