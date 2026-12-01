"""Application preparation workflow (LangGraph): evidence -> generate -> fact-check (retry once) -> interview prep -> save.
Hard rule: no claim may go beyond the profile. Validation is deterministic Python, not another LLM."""
import json
import logging
import re
from datetime import datetime
from typing import TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import rag
from app.ai.llm import run_structured
from app.ai.matching import norm_skill, profile_skill_set
from app.ai.prompts import INTERVIEW_PREP, PRACTICE_EVAL, PREP_MATERIALS
from app.models import Application, Job, User, UserProfile
from app.schemas.ai import InterviewPrep, PracticeFeedback, PrepPack
from app.schemas.profile import ProfileData
from app.services import application_service as apps

log = logging.getLogger(__name__)
MAX_ATTEMPTS = 2
NUM = re.compile(r"\d+(?:\.\d+)?%?")


class PrepState(TypedDict, total=False):
    job_id: str
    evidence: list[str]
    pack: dict
    warnings: list[str]
    attempts: int
    interview: dict


def _profile(db: Session) -> UserProfile:
    return db.scalar(select(UserProfile).join(User, User.id == UserProfile.user_id))


def _contains(text: str, term: str) -> bool:
    return bool(re.search(rf"(?<![a-z0-9]){re.escape(term.lower())}(?![a-z0-9])", text.lower()))


def validate_facts(pack: PrepPack, profile: ProfileData, resume_text: str, missing: list[str]) -> list[str]:
    """Deterministic guardrail: unsupported skills, claimed missing skills, invented numbers."""
    corpus = (resume_text + " " + json.dumps(profile.model_dump())).lower()
    have = profile_skill_set(profile)
    warnings = []
    for s in pack.skills_claimed:
        if norm_skill(s) not in have and not _contains(corpus, s):
            warnings.append(f"Claims skill not in profile: {s}")
    texts = [pack.tailored_summary, *pack.resume_bullets, pack.cover_letter, pack.recruiter_message]
    for s in missing:
        if any(_contains(t, s) for t in texts):
            warnings.append(f"Mentions skill the profile lacks: {s}")
    for t in [pack.tailored_summary, *pack.resume_bullets]:
        for n in NUM.findall(t):
            if n not in corpus:
                warnings.append(f"Number not found in profile: {n}")
    return list(dict.fromkeys(warnings))


def retrieve_evidence(state: PrepState, config) -> dict:
    db: Session = config["configurable"]["db"]
    job, prof = db.get(Job, state["job_id"]), _profile(db)
    query = " ".join([job.title, *job.required_skills])[:500]
    try:
        chunks = [c["text"] for c in rag.retrieve(query, k=6)]
    except Exception:
        log.exception("evidence retrieval failed; using structured profile")
        chunks = []
    if not chunks:
        chunks = [c.text for c in rag.chunks_from_profile(ProfileData(**prof.data))][:6]
    return {"evidence": chunks, "attempts": 0}


def generate(state: PrepState, config) -> dict:
    db: Session = config["configurable"]["db"]
    job, prof = db.get(Job, state["job_id"]), _profile(db)
    data = ProfileData(**prof.data)
    req = job.requirements or {}
    fb = ""
    if state.get("warnings"):
        fb = "PREVIOUS ATTEMPT PROBLEMS — fix all of them:\n" + "\n".join(f"- {w}" for w in state["warnings"])
    pack = run_structured(db, "prep_materials", PREP_MATERIALS, {
        "title": job.title, "company": job.company, "required": job.required_skills,
        "responsibilities": req.get("responsibilities", []), "missing": job.missing_skills,
        "name": data.name or "the candidate", "skills": data.skills, "evidence": "\n---\n".join(state["evidence"]),
        "feedback": fb}, PrepPack, strong=True, job_id=job.id)
    return {"pack": pack.model_dump(), "attempts": state.get("attempts", 0) + 1}


def validate(state: PrepState, config) -> dict:
    db: Session = config["configurable"]["db"]
    job, prof = db.get(Job, state["job_id"]), _profile(db)
    return {"warnings": validate_facts(PrepPack(**state["pack"]), ProfileData(**prof.data), prof.resume_text, job.missing_skills)}


def route_validation(state: PrepState) -> str:
    return "generate" if state["warnings"] and state["attempts"] < MAX_ATTEMPTS else "interview_prep"


def interview_prep(state: PrepState, config) -> dict:
    db: Session = config["configurable"]["db"]
    job = db.get(Job, state["job_id"])
    req = job.requirements or {}
    out = run_structured(db, "interview_prep", INTERVIEW_PREP, {
        "title": job.title, "company": job.company, "required": job.required_skills,
        "responsibilities": req.get("responsibilities", []),
        "evidence": "\n---\n".join(e[:500] for e in state["evidence"][:4])}, InterviewPrep, job_id=job.id)
    return {"interview": out.model_dump()}


def save_drafts(state: PrepState, config) -> dict:
    db: Session = config["configurable"]["db"]
    prof = _profile(db)
    app, _ = apps.save_job(db, db.get(User, prof.user_id), state["job_id"])
    app.drafts = {"pack": state["pack"], "interview": state["interview"], "warnings": state["warnings"],
                  "validated": not state["warnings"], "approved": False, "profile_version": prof.version,
                  "generated_at": datetime.utcnow().isoformat()}
    db.commit()
    return {}


def build_prep_graph():
    g = StateGraph(PrepState)
    for name, fn in [("retrieve_evidence", retrieve_evidence), ("generate", generate), ("validate", validate),
                     ("interview_prep", interview_prep), ("save_drafts", save_drafts)]:
        g.add_node(name, fn)
    g.add_edge(START, "retrieve_evidence")
    g.add_edge("retrieve_evidence", "generate")
    g.add_edge("generate", "validate")
    g.add_conditional_edges("validate", route_validation)
    g.add_edge("interview_prep", "save_drafts")
    g.add_edge("save_drafts", END)
    return g.compile(checkpointer=MemorySaver())


_graph = None


def prepare_application(db: Session, job_id: str, force: bool = False) -> dict:
    """Returns drafts. Existing drafts are reused unless force=True (saves tokens)."""
    global _graph
    job = db.get(Job, job_id)
    if job.match_score is None:
        raise ValueError("Analyze the job first")
    app = db.scalar(select(Application).where(Application.job_id == job_id))
    if app and app.drafts and not force:
        return app.drafts
    _graph = _graph or build_prep_graph()
    _graph.invoke({"job_id": job_id}, {"configurable": {"db": db, "thread_id": f"prep-{job_id}-{datetime.utcnow().timestamp()}"}})
    db.expire_all()
    return db.scalar(select(Application).where(Application.job_id == job_id)).drafts


def approve_drafts(db: Session, job_id: str) -> dict:
    """Human-in-the-loop gate: drafts are unusable until explicitly approved."""
    app = db.scalar(select(Application).where(Application.job_id == job_id))
    if not app or not app.drafts:
        raise ValueError("No drafts to approve")
    if not app.drafts.get("validated"):
        raise ValueError("Drafts have unresolved fact-check warnings; regenerate or edit them first")
    app.drafts = {**app.drafts, "approved": True}
    db.commit()
    return app.drafts


# ---- interview practice ----
def practice_question(db: Session, job_id: str, index: int) -> dict:
    app = db.scalar(select(Application).where(Application.job_id == job_id))
    if not app or not app.drafts:
        raise ValueError("Prepare the application first")
    qs = [{"category": k, "question": q} for k, v in app.drafts["interview"].items() for q in v]
    if not qs:
        raise ValueError("No questions generated")
    return {"index": index % len(qs), "total": len(qs), **qs[index % len(qs)]}


def practice_evaluate(db: Session, job_id: str, question: str, answer: str) -> PracticeFeedback:
    job = db.get(Job, job_id)
    try:
        evidence = "\n".join(c["text"][:400] for c in rag.retrieve(question, k=3))
    except Exception:
        evidence = ""
    return run_structured(db, "practice_eval", PRACTICE_EVAL, {
        "title": job.title, "question": question, "answer": answer[:3000], "evidence": evidence or "(none)"},
        PracticeFeedback, job_id=job_id)
