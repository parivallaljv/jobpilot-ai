from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.auth import current_user
from app.db import get_db
from app.models import Job, User
from app.schemas.job import JobCreate, JobCreated, JobOut, JobTextCreate, JobUrlImport
from app.services import job_service as svc

router = APIRouter(prefix="/jobs", tags=["jobs"], dependencies=[Depends(current_user)])


def _wrap(call):
    try:
        job, dup = call()
    except svc.JobImportError as e:
        raise HTTPException(422, str(e))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(502, f"Job extraction failed: {e}")
    return JobCreated(job=JobOut.model_validate(job), duplicate=dup)


@router.post("", response_model=JobCreated)
def create_job(body: JobCreate, db: Session = Depends(get_db)):
    return _wrap(lambda: svc.create_job(db, body))


@router.post("/from-text", response_model=JobCreated)
def create_from_text(body: JobTextCreate, db: Session = Depends(get_db)):
    return _wrap(lambda: svc.create_from_text(db, body.description, body.source_url))


@router.post("/import-url", response_model=JobCreated)
def import_url(body: JobUrlImport, db: Session = Depends(get_db)):
    return _wrap(lambda: svc.import_url(db, body.url))


@router.get("", response_model=list[JobOut])
def list_jobs(
    db: Session = Depends(get_db), q: str | None = None, title: str | None = None, company: str | None = None,
    location: str | None = None, work_mode: str | None = None, max_experience: float | None = None,
    min_salary: int | None = None, since: datetime | None = None, min_score: float | None = None,
    sort: str = Query("newest", pattern="^(newest|score)$"), limit: int = 50, offset: int = 0,
):
    return svc.list_jobs(
        db, q=q, title=title, company=company, location=location, work_mode=work_mode,
        max_experience=max_experience, min_salary=min_salary, since=since, min_score=min_score,
        sort=sort, limit=limit, offset=offset,
    )


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: str, db: Session = Depends(get_db)):
    if not (job := db.get(Job, job_id)):
        raise HTTPException(404, "Job not found")
    return job


@router.delete("/{job_id}", status_code=204)
def delete_job(job_id: str, db: Session = Depends(get_db)):
    if not (job := db.get(Job, job_id)):
        raise HTTPException(404, "Job not found")
    db.delete(job)
    db.commit()
