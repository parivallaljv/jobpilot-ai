"""Discovery pipeline: fetch -> Python prefilter -> dedupe -> analyze only NEW relevant jobs -> notify.
LLM calls happen only inside analyze_job, so irrelevant/duplicate jobs cost zero tokens."""
import logging
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.graph import analyze_job
from app.ai.matching import _role_ratio, norm_skill, profile_skill_set
from app.config import settings
from app.models import User, UserProfile
from app.schemas.job import JobCreate
from app.schemas.profile import Preferences, ProfileData
from app.services import job_service, notify
from app.sources import remotive

log = logging.getLogger(__name__)
MAX_AGE_DAYS = 30


def is_relevant(job: JobCreate, profile: ProfileData, prefs: Preferences, now: datetime | None = None) -> bool:
    now = now or datetime.utcnow()
    if job.posted_at and job.posted_at < now - timedelta(days=MAX_AGE_DAYS):
        return False
    if prefs.preferred_roles and _role_ratio(job.title, prefs.preferred_roles) >= 0.5:
        return True
    head = f"{job.title} {job.description[:1500]}".lower()
    hits = sum(1 for s in profile_skill_set(profile) if s and s in head)
    return hits >= 2


def run_discovery(db: Session, query: str | None = None, analyze: bool = True, fetch=remotive.fetch_jobs) -> dict:
    prof = db.scalar(select(UserProfile).join(User, User.id == UserProfile.user_id))
    profile, prefs = ProfileData(**prof.data), Preferences(
        preferred_roles=prof.preferred_roles, preferred_locations=prof.preferred_locations,
        work_modes=prof.work_modes, min_salary=prof.min_salary)
    summary = {"fetched": 0, "relevant": 0, "new": 0, "analyzed": 0, "priority": [], "errors": []}
    try:
        fetched = fetch(query)
    except Exception as e:
        log.exception("source fetch failed")
        return {**summary, "errors": [f"fetch failed: {e}"]}
    summary["fetched"] = len(fetched)
    relevant = [j for j in fetched if is_relevant(j, profile, prefs)]
    summary["relevant"] = len(relevant)
    new_jobs = []
    for j in relevant:
        job, dup = job_service.create_job(db, j, source="remotive")
        if not dup:
            new_jobs.append(job)
    summary["new"] = len(new_jobs)
    if analyze:
        for job in new_jobs[: settings.max_analyze_per_run]:
            try:
                analyzed, _ = analyze_job(db, job.id)
            except Exception as e:  # keep going; job stays stored and can be analyzed later
                summary["errors"].append(f"{job.title}: {e}")
                continue
            summary["analyzed"] += 1
            if analyzed.recommendation == "priority":
                summary["priority"].append({"id": analyzed.id, "title": analyzed.title, "score": analyzed.match_score})
                notify.priority_alert(analyzed)
    return summary
