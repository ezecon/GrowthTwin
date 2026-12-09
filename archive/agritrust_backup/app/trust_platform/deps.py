from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from .database import get_db
from .models import User, Role
from .security import decode_token


bearer_scheme = HTTPBearer(auto_error=False)


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
):
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    subject = decode_token(token)

    if not subject:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token",
        )

    user = db.get(User, int(subject))

    if not user or not user.is_active:
        raise HTTPException(
            status_code=401,
            detail="Inactive or unknown account",
        )

    return user


def admin_user(user: User = Depends(current_user)):
    if user.role != Role.admin:
        raise HTTPException(
            status_code=403,
            detail="Administrator access required",
        )

    return user
