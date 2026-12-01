from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.api.auth import current_user
from app.db import get_db
from app.models import User
from app.schemas.profile import ProfileOut, ProfileUpdate
from app.services import profile_service as svc

router = APIRouter(prefix="/profile", tags=["profile"])
MAX_PDF_BYTES = 5 * 1024 * 1024


@router.post("/resume")
async def upload_resume(file: UploadFile, db: Session = Depends(get_db), user: User = Depends(current_user)):
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(400, "Upload a PDF file")
    content = await file.read(MAX_PDF_BYTES + 1)
    if len(content) > MAX_PDF_BYTES:
        raise HTTPException(413, "PDF too large (max 5MB)")
    try:
        profile, reused = svc.ingest_resume(db, user, content)
    except svc.ResumeError as e:
        raise HTTPException(422, str(e))
    except Exception as e:  # LLM/provider failure after retries
        raise HTTPException(502, f"Profile extraction failed: {e}")
    return {"profile": profile, "reused": reused}


@router.get("", response_model=ProfileOut)
def get_profile(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return svc.get_profile(db, user)


@router.put("", response_model=ProfileOut)
def update_profile(body: ProfileUpdate, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return svc.update_profile(db, user, body)
