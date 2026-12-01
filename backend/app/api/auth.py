import hmac
import time

import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.models import User, UserProfile

router = APIRouter(prefix="/auth", tags=["auth"])
bearer = HTTPBearer(auto_error=False)
OWNER_EMAIL = "owner@jobpilot.local"
TOKEN_TTL = 60 * 60 * 24 * 7


class LoginIn(BaseModel):
    password: str


def get_owner(db: Session) -> User:
    """Single-user app: lazily create the one user + empty profile."""
    user = db.scalar(select(User).where(User.email == OWNER_EMAIL))
    if not user:
        user = User(email=OWNER_EMAIL)
        db.add(user)
        db.flush()
        db.add(UserProfile(user_id=user.id))
        db.commit()
    return user


def current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)
) -> User:
    if not creds:
        raise HTTPException(401, "Not authenticated")
    try:
        jwt.decode(creds.credentials, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "Invalid or expired token")
    return get_owner(db)


@router.post("/login")
def login(body: LoginIn):
    if not hmac.compare_digest(body.password, settings.app_password):
        raise HTTPException(401, "Wrong password")
    token = jwt.encode({"exp": int(time.time()) + TOKEN_TTL}, settings.jwt_secret, algorithm="HS256")
    return {"access_token": token, "token_type": "bearer"}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return {"id": user.id, "name": user.name}
