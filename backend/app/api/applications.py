from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.auth import current_user
from app.db import get_db
from app.models import Application, Job, User
from app.services import application_service as svc

router = APIRouter(tags=["applications"], dependencies=[Depends(current_user)])


class AppUpdate(BaseModel):
    status: str | None = None
    notes: str | None = None
    follow_up_at: datetime | None = None


class InterviewIn(BaseModel):
    round: str
    at: datetime | None = None
    notes: str = ""


def _run(fn):
    try:
        return fn()
    except svc.AppError as e:
        raise HTTPException(404 if "not found" in str(e) else 422, str(e))


@router.post("/jobs/{job_id}/save")
def save_job(job_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    app, created = _run(lambda: svc.save_job(db, user, job_id))
    return {"application_id": app.id, "status": app.status, "created": created}


@router.get("/applications")
def list_applications(status: str | None = None, db: Session = Depends(get_db)):
    return svc.list_applications(db, status)


@router.get("/applications/by-job/{job_id}")
def by_job(job_id: str, db: Session = Depends(get_db)):
    app = db.scalar(select(Application).where(Application.job_id == job_id))
    if not app:
        return None
    return {**svc.app_dict(app, db.get(Job, job_id)), "drafts": app.drafts}


@router.patch("/applications/{app_id}")
def update_application(app_id: str, body: AppUpdate, db: Session = Depends(get_db)):
    a = _run(lambda: svc.update_application(db, app_id, **body.model_dump(exclude_unset=True)))
    return svc.app_dict(a, db.get(Job, a.job_id))


@router.post("/applications/{app_id}/interviews")
def add_interview(app_id: str, body: InterviewIn, db: Session = Depends(get_db)):
    a = _run(lambda: svc.add_interview(db, app_id, body.round, body.at, body.notes))
    return svc.app_dict(a, db.get(Job, a.job_id))


@router.get("/dashboard/stats")
def dashboard_stats(db: Session = Depends(get_db)):
    return {**svc.stats(db), "upcoming_interviews": svc.upcoming_interviews(db)}
