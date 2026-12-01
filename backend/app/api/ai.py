import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.ai import prep
from app.ai.chat import chat_turn
from app.ai.graph import analyze_job
from app.api.auth import current_user
from app.config import settings
from app.db import get_db
from app.models import AIRun, Job
from app.schemas.job import JobOut

router = APIRouter(tags=["ai"], dependencies=[Depends(current_user)])


def _job_or_404(db: Session, job_id: str) -> Job:
    if not (job := db.get(Job, job_id)):
        raise HTTPException(404, "Job not found")
    return job


@router.post("/jobs/{job_id}/analyze")
def analyze(job_id: str, force: bool = False, db: Session = Depends(get_db)):
    _job_or_404(db, job_id)
    try:
        job, cached = analyze_job(db, job_id, force)
    except Exception as e:
        raise HTTPException(502, f"Analysis failed: {e}")
    return {"job": JobOut.model_validate(job), "cached": cached, "breakdown": job.score_breakdown}


@router.post("/jobs/{job_id}/prepare")
def prepare(job_id: str, force: bool = False, db: Session = Depends(get_db)):
    _job_or_404(db, job_id)
    try:
        return prep.prepare_application(db, job_id, force)
    except ValueError as e:
        raise HTTPException(422, str(e))
    except Exception as e:
        raise HTTPException(502, f"Preparation failed: {e}")


@router.post("/jobs/{job_id}/prepare/approve")
def approve(job_id: str, db: Session = Depends(get_db)):
    try:
        return prep.approve_drafts(db, job_id)
    except ValueError as e:
        raise HTTPException(422, str(e))


class PracticeQ(BaseModel):
    index: int = 0


class PracticeA(BaseModel):
    question: str
    answer: str = Field(min_length=1)


@router.post("/jobs/{job_id}/practice/question")
def practice_q(job_id: str, body: PracticeQ, db: Session = Depends(get_db)):
    try:
        return prep.practice_question(db, job_id, body.index)
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.post("/jobs/{job_id}/practice/answer")
def practice_a(job_id: str, body: PracticeA, db: Session = Depends(get_db)):
    _job_or_404(db, job_id)
    try:
        return prep.practice_evaluate(db, job_id, body.question, body.answer)
    except Exception as e:
        raise HTTPException(502, f"Evaluation failed: {e}")


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    thread_id: str | None = None


class ConfirmIn(BaseModel):
    thread_id: str
    approve: bool


def _graph(request: Request):
    g = getattr(request.app.state, "chat_graph", None)
    if g is None:
        raise HTTPException(503, "Chat is unavailable (LLM or MCP server failed to start)")
    return g


@router.post("/ai/chat")
async def chat(body: ChatIn, request: Request, db: Session = Depends(get_db)):
    try:
        return await chat_turn(_graph(request), db, body.thread_id or str(uuid.uuid4()), message=body.message)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(502, f"Chat failed: {e}")


@router.post("/ai/chat/confirm")
async def chat_confirm(body: ConfirmIn, request: Request, db: Session = Depends(get_db)):
    try:
        return await chat_turn(_graph(request), db, body.thread_id, approve=body.approve)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(502, f"Chat failed: {e}")


@router.get("/ai/stats")
def ai_stats(db: Session = Depends(get_db)):
    """Observability: per-task calls, tokens, latency, errors, estimated cost."""
    rows = db.execute(select(
        AIRun.task_type, func.count(), func.sum(AIRun.input_tokens), func.sum(AIRun.output_tokens),
        func.avg(AIRun.latency_ms), func.sum(case((AIRun.error != "", 1), else_=0)),
    ).group_by(AIRun.task_type)).all()
    out = []
    for task, n, tin, tout, lat, errs in rows:
        tin, tout = tin or 0, tout or 0
        cost = (tin * settings.price_in_per_mtok + tout * settings.price_out_per_mtok) / 1e6
        out.append({"task": task, "calls": n, "input_tokens": tin, "output_tokens": tout,
                    "avg_latency_ms": round(lat or 0), "errors": errs or 0,
                    "est_cost_usd": round(cost, 4) if settings.price_in_per_mtok or settings.price_out_per_mtok else None})
    return out


@router.get("/ai/runs")
def ai_runs(limit: int = 50, db: Session = Depends(get_db)):
    runs = db.scalars(select(AIRun).order_by(AIRun.created_at.desc()).limit(min(limit, 200)))
    return [{"id": r.id, "task": r.task_type, "model": r.model_name, "prompt_version": r.prompt_version,
             "input_tokens": r.input_tokens, "output_tokens": r.output_tokens, "latency_ms": r.latency_ms,
             "error": r.error, "created_at": r.created_at} for r in runs]
