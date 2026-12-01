from collections import Counter
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Application, ApplicationEvent, Job, User

STATUSES = ["discovered", "shortlisted", "applied", "assessment", "interview", "offer", "rejected"]
RESPONDED = {"assessment", "interview", "offer", "rejected"}


class AppError(ValueError):
    pass


def _event(db: Session, app: Application, old: str, new: str) -> None:
    db.add(ApplicationEvent(application_id=app.id, from_status=old, to_status=new))


def save_job(db: Session, user: User, job_id: str) -> tuple[Application, bool]:
    """Shortlist a job (idempotent). Returns (application, created)."""
    if not db.get(Job, job_id):
        raise AppError("Job not found")
    app = db.scalar(select(Application).where(Application.job_id == job_id))
    if app:
        return app, False
    app = Application(user_id=user.id, job_id=job_id, status="shortlisted")
    db.add(app)
    db.flush()
    _event(db, app, "", "shortlisted")
    db.commit()
    return app, True


def update_application(db: Session, app_id: str, *, status: str | None = None, notes: str | None = None,
                       follow_up_at: datetime | None = None) -> Application:
    app = db.get(Application, app_id)
    if not app:
        raise AppError("Application not found")
    if status and status != app.status:
        if status not in STATUSES:
            raise AppError(f"Invalid status; use one of {STATUSES}")
        _event(db, app, app.status, status)
        app.status = status
        if status == "applied" and not app.applied_at:
            app.applied_at = datetime.utcnow()
    if notes is not None:
        app.notes = notes
    if follow_up_at is not None:
        app.follow_up_at = follow_up_at
    db.commit()
    return app


def add_interview(db: Session, app_id: str, round_name: str, at: datetime | None, notes: str = "") -> Application:
    app = db.get(Application, app_id)
    if not app:
        raise AppError("Application not found")
    app.interviews = [*app.interviews, {"round": round_name, "at": at.isoformat() if at else None, "notes": notes}]
    if app.status in ("shortlisted", "applied", "assessment"):
        _event(db, app, app.status, "interview")
        app.status = "interview"
    db.commit()
    return app


def app_dict(app: Application, job: Job) -> dict:
    return {
        "id": app.id, "job_id": job.id, "title": job.title, "company": job.company, "status": app.status,
        "match_score": job.match_score, "applied_at": app.applied_at, "follow_up_at": app.follow_up_at,
        "notes": app.notes, "interviews": app.interviews, "has_drafts": bool(app.drafts),
    }


def list_applications(db: Session, status: str | None = None) -> list[dict]:
    stmt = select(Application, Job).join(Job, Job.id == Application.job_id).order_by(Application.created_at.desc())
    if status:
        stmt = stmt.where(Application.status == status)
    return [app_dict(a, j) for a, j in db.execute(stmt)]


def due_followups(db: Session, now: datetime | None = None) -> list[dict]:
    now = now or datetime.utcnow()
    stmt = (select(Application, Job).join(Job, Job.id == Application.job_id)
            .where(Application.follow_up_at <= now, Application.status.in_(["shortlisted", "applied", "assessment", "interview"])))
    return [app_dict(a, j) for a, j in db.execute(stmt)]


def upcoming_interviews(db: Session) -> list[dict]:
    now = datetime.utcnow().isoformat()
    out = []
    for a, j in db.execute(select(Application, Job).join(Job, Job.id == Application.job_id)):
        out += [{"job": j.title, "company": j.company, **i} for i in a.interviews if (i.get("at") or "") >= now]
    return sorted(out, key=lambda x: x["at"])


def stats(db: Session) -> dict:
    """All SQL/Python — no LLM. Conversion uses status history, so moving a card back doesn't lose it."""
    by_status = dict(db.execute(select(Application.status, func.count()).group_by(Application.status)).all())
    reached: dict[str, set] = {}
    for app_id, to in db.execute(select(ApplicationEvent.application_id, ApplicationEvent.to_status)):
        reached.setdefault(to, set()).add(app_id)
    applied = len(reached.get("applied", set()))
    responded = len(set().union(*(reached.get(s, set()) for s in RESPONDED)))
    interviews = len(reached.get("interview", set()))
    pct = lambda n: round(100 * n / applied, 1) if applied else None  # noqa: E731
    missing = Counter(s for (m,) in db.execute(select(Job.missing_skills)) for s in (m or []))
    return {
        "jobs_total": db.scalar(select(func.count()).select_from(Job)),
        "jobs_analyzed": db.scalar(select(func.count()).where(Job.match_score.is_not(None))),
        "avg_match_score": db.scalar(select(func.avg(Job.match_score))),
        "by_status": {s: by_status.get(s, 0) for s in STATUSES},
        "applied_total": applied, "response_rate_pct": pct(responded), "interview_rate_pct": pct(interviews),
        "offers": len(reached.get("offer", set())),
        "top_missing_skills": missing.most_common(5),
        "due_followups": len(due_followups(db)),
    }
