"""Plain functions behind the MCP tools (and reusable by the API). They enforce write confirmation."""
from sqlalchemy.orm import Session

from app.ai import rag
from app.api.auth import get_owner
from app.models import Job
from app.services import application_service as apps
from app.services import job_service as jobs
from app.services import profile_service as profiles


def job_summary(j: Job) -> dict:
    return {"id": j.id, "title": j.title, "company": j.company, "location": j.location, "work_mode": j.work_mode,
            "match_score": j.match_score, "recommendation": j.recommendation, "missing_skills": j.missing_skills}


def search_jobs(db: Session, query: str = "", location: str = "", min_score: float | None = None,
                sort: str = "score", limit: int = 10) -> list[dict]:
    return [job_summary(j) for j in jobs.list_jobs(db, q=query or None, location=location or None,
                                                   min_score=min_score, sort=sort, limit=min(limit, 25))]


def get_job_details(db: Session, job_id: str) -> dict:
    j = db.get(Job, job_id)
    if not j:
        return {"error": "Job not found"}
    return {**job_summary(j), "description": j.description[:3000], "required_skills": j.required_skills,
            "matched_skills": j.matched_skills, "explanation": j.match_explanation, "score_breakdown": j.score_breakdown}


def get_profile(db: Session) -> dict:
    return profiles.get_profile(db, get_owner(db)).model_dump()


def search_profile(query: str, k: int = 5) -> list[dict]:
    return rag.retrieve(query, k=min(k, 8))


def save_job(db: Session, job_id: str, confirm: bool = False) -> dict:
    j = db.get(Job, job_id)
    if not j:
        return {"error": "Job not found"}
    if not confirm:
        return {"requires_confirmation": True, "action": f"Shortlist '{j.title}' at {j.company}"}
    app, created = apps.save_job(db, get_owner(db), job_id)
    return {"saved": True, "created": created, "application_id": app.id, "status": app.status}


def get_applications(db: Session, status: str = "") -> dict:
    return {"applications": apps.list_applications(db, status or None), "upcoming_interviews": apps.upcoming_interviews(db)}


def update_application(db: Session, application_id: str, status: str = "", notes: str = "", confirm: bool = False) -> dict:
    if not confirm:
        return {"requires_confirmation": True, "action": f"Update application {application_id}: status={status or '-'}, notes={'yes' if notes else '-'}"}
    try:
        a = apps.update_application(db, application_id, status=status or None, notes=notes or None)
    except apps.AppError as e:
        return {"error": str(e)}
    return {"updated": True, "application_id": a.id, "status": a.status}


def get_job_stats(db: Session) -> dict:
    return apps.stats(db)
