import hashlib
import io
import logging

from pypdf import PdfReader
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import rag
from app.ai.llm import run_structured
from app.ai.prompts import PROFILE_EXTRACT
from app.models import User, UserProfile
from app.schemas.profile import ProfileData, ProfileOut, ProfileUpdate, Preferences

MAX_RESUME_CHARS = 20_000
log = logging.getLogger(__name__)


class ResumeError(ValueError):
    pass


def extract_pdf_text(pdf_bytes: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
        text = "\n".join(page.extract_text() or "" for page in reader.pages).strip()
    except Exception as e:
        raise ResumeError(f"Could not read PDF: {e}")
    if len(text) < 50:
        raise ResumeError("No extractable text found (scanned PDF?)")
    return text[:MAX_RESUME_CHARS]


def _profile(db: Session, user: User) -> UserProfile:
    return db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))


def to_out(p: UserProfile) -> ProfileOut:
    return ProfileOut(
        data=ProfileData(**p.data) if p.data else ProfileData(),
        preferences=Preferences(
            preferred_roles=p.preferred_roles, preferred_locations=p.preferred_locations,
            work_modes=p.work_modes, min_salary=p.min_salary,
        ),
        version=p.version,
        has_resume=bool(p.resume_text),
    )


def get_profile(db: Session, user: User) -> ProfileOut:
    return to_out(_profile(db, user))


def reindex(p: UserProfile) -> None:
    """Sync vectors with the profile; an embedding outage must not block profile saves."""
    try:
        rag.index_profile(ProfileData(**p.data))
    except Exception:
        log.exception("profile reindex failed")


def resync_vectors(db: Session) -> int:
    """Rebuild the vector store from Postgres. Free hosts have an ephemeral disk, so Chroma can come up empty."""
    n = 0
    for p in db.scalars(select(UserProfile)):
        if p.data:
            reindex(p)
            n += 1
    return n


def _apply_data(p: UserProfile, data: ProfileData) -> None:
    p.data = data.model_dump()
    p.skills = data.skills
    p.experience_years = data.experience_years


def ingest_resume(db: Session, user: User, pdf_bytes: bytes) -> tuple[ProfileOut, bool]:
    """Returns (profile, reused). Identical resume re-upload skips extraction (no LLM call)."""
    text = extract_pdf_text(pdf_bytes)
    digest = hashlib.sha256(text.encode()).hexdigest()
    p = _profile(db, user)
    if p.resume_hash == digest and p.data:
        return to_out(p), True
    data = run_structured(db, "profile_extract", PROFILE_EXTRACT, {"resume_text": text}, ProfileData)
    p.resume_text, p.resume_hash = text, digest
    _apply_data(p, data)
    p.version += 1
    db.commit()
    reindex(p)
    return to_out(p), False


def update_profile(db: Session, user: User, upd: ProfileUpdate) -> ProfileOut:
    p = _profile(db, user)
    changed = data_changed = False
    if upd.data is not None and upd.data.model_dump() != p.data:
        _apply_data(p, upd.data)
        changed = data_changed = True
    if upd.preferences is not None:
        pr = upd.preferences
        new = (pr.preferred_roles, pr.preferred_locations, pr.work_modes, pr.min_salary)
        if new != (p.preferred_roles, p.preferred_locations, p.work_modes, p.min_salary):
            p.preferred_roles, p.preferred_locations, p.work_modes, p.min_salary = new
            changed = True
    if changed:
        p.version += 1  # invalidates cached job analyses
        db.commit()
    if data_changed:
        reindex(p)
    return to_out(p)
