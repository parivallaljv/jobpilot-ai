"""Job analysis workflow (LangGraph): cache check -> extract -> retrieve profile -> score -> explain -> save."""
import hashlib
import logging
import re
from typing import TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import rag
from app.ai.llm import run_structured
from app.ai.matching import MatchResult, score_job, template_explanation
from app.ai.prompts import EXPLAIN, JOB_REQUIREMENTS, PROMPT_VERSIONS
from app.config import settings
from app.models import Job, User, UserProfile
from app.schemas.ai import Explanation, JobRequirements
from app.schemas.profile import Preferences, ProfileData

log = logging.getLogger(__name__)
JD_CHARS = 6000


class JobAnalysisState(TypedDict, total=False):
    job_id: str
    force: bool
    analysis_key: str
    cached: bool
    requirements: dict
    context: list[dict]
    match: MatchResult
    explanation: str
    explanation_source: str  # llm | template | template-fallback


def norm_jd(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def jd_hash(text: str) -> str:
    return hashlib.sha256((norm_jd(text) + PROMPT_VERSIONS["job_requirements"]).encode()).hexdigest()


def analysis_key(job: Job, profile_version: int) -> str:
    raw = f"{jd_hash(job.description)}|{profile_version}|{PROMPT_VERSIONS['explain']}|{settings.threshold_normal}"
    return hashlib.sha256(raw.encode()).hexdigest()


def _profile(db: Session) -> UserProfile:
    return db.scalar(select(UserProfile).join(User, User.id == UserProfile.user_id))


def _prefs(p: UserProfile) -> Preferences:
    return Preferences(preferred_roles=p.preferred_roles, preferred_locations=p.preferred_locations,
                       work_modes=p.work_modes, min_salary=p.min_salary)


# ---- nodes (db is passed through config["configurable"]["db"]) ----
def check_cache(state: JobAnalysisState, config) -> dict:
    db: Session = config["configurable"]["db"]
    job, prof = db.get(Job, state["job_id"]), _profile(db)
    key = analysis_key(job, prof.version)
    cached = bool(not state.get("force") and job.analysis_key == key and job.match_score is not None)
    return {"analysis_key": key, "cached": cached}


def extract_requirements(state: JobAnalysisState, config) -> dict:
    db: Session = config["configurable"]["db"]
    job = db.get(Job, state["job_id"])
    h = jd_hash(job.description)
    if job.jd_hash == h and job.requirements and not state.get("force"):
        return {"requirements": job.requirements}  # JD unchanged -> no LLM call, only re-score
    req = run_structured(db, "job_requirements", JOB_REQUIREMENTS, {"text": job.description[:JD_CHARS]},
                         JobRequirements, job_id=job.id)
    job.requirements, job.jd_hash, job.required_skills = req.model_dump(), h, req.required_skills
    if req.experience_min is not None and job.experience_min is None:
        job.experience_min = req.experience_min
    db.commit()
    return {"requirements": job.requirements}


def retrieve_profile(state: JobAnalysisState, config) -> dict:
    db: Session = config["configurable"]["db"]
    job, req = db.get(Job, state["job_id"]), JobRequirements(**state["requirements"])
    query = " ".join([job.title, *req.required_skills, *req.responsibilities])[:500]
    try:
        return {"context": rag.retrieve(query, k=5)}
    except Exception:  # embeddings outage: fall back to structured profile only
        log.exception("profile retrieval failed")
        return {"context": []}


def evaluate_match(state: JobAnalysisState, config) -> dict:
    db: Session = config["configurable"]["db"]
    job, prof = db.get(Job, state["job_id"]), _profile(db)
    m = score_job(JobRequirements(**state["requirements"]), ProfileData(**prof.data), _prefs(prof),
                  [c["text"] for c in state["context"]], job.title, job.location, job.work_mode)
    return {"match": m}


def route_after_match(state: JobAnalysisState) -> str:
    return "generate_explanation" if state["match"].score >= settings.threshold_normal else "template_explanation"


def generate_explanation(state: JobAnalysisState, config) -> dict:
    db: Session = config["configurable"]["db"]
    job, m = db.get(Job, state["job_id"]), state["match"]
    evidence = "\n".join(f"- {c['text'][:400]}" for c in state["context"][:3]) or "(none retrieved)"
    try:
        out = run_structured(db, "explain", EXPLAIN, {
            "title": job.title, "company": job.company, "score": m.score, "recommendation": m.recommendation,
            "breakdown": {k: v["points"] for k, v in m.breakdown.items()}, "matched": m.matched, "missing": m.missing,
            "evidence": evidence}, Explanation, job_id=job.id)
        return {"explanation": out.explanation, "explanation_source": "llm"}
    except Exception:  # resilience: analysis still succeeds with a deterministic explanation
        log.exception("explanation failed; using template")
        return {"explanation": template_explanation(job.title, m), "explanation_source": "template-fallback"}


def template_node(state: JobAnalysisState, config) -> dict:
    job = config["configurable"]["db"].get(Job, state["job_id"])
    return {"explanation": template_explanation(job.title, state["match"]), "explanation_source": "template"}


def save_results(state: JobAnalysisState, config) -> dict:
    db: Session = config["configurable"]["db"]
    job, m = db.get(Job, state["job_id"]), state["match"]
    job.match_score, job.score_breakdown, job.recommendation = m.score, m.breakdown, m.recommendation
    job.matched_skills, job.missing_skills, job.match_explanation = m.matched, m.missing, state["explanation"]
    job.analysis_key = state["analysis_key"]
    db.commit()
    return {}


def build_analysis_graph():
    g = StateGraph(JobAnalysisState)
    for name, fn in [("check_cache", check_cache), ("extract_requirements", extract_requirements),
                     ("retrieve_profile", retrieve_profile), ("evaluate_match", evaluate_match),
                     ("generate_explanation", generate_explanation), ("template_explanation", template_node),
                     ("save_results", save_results)]:
        g.add_node(name, fn)
    g.add_edge(START, "check_cache")
    g.add_conditional_edges("check_cache", lambda s: END if s["cached"] else "extract_requirements")
    g.add_edge("extract_requirements", "retrieve_profile")
    g.add_edge("retrieve_profile", "evaluate_match")
    g.add_conditional_edges("evaluate_match", route_after_match)
    g.add_edge("generate_explanation", "save_results")
    g.add_edge("template_explanation", "save_results")
    g.add_edge("save_results", END)
    return g.compile(checkpointer=MemorySaver())


_graph = None


def analyze_job(db: Session, job_id: str, force: bool = False) -> tuple[Job, bool]:
    """Run the analysis graph. Returns (job, was_cached)."""
    global _graph
    _graph = _graph or build_analysis_graph()
    cfg = {"configurable": {"db": db, "thread_id": f"analysis-{job_id}"}}
    out = _graph.invoke({"job_id": job_id, "force": force}, cfg)
    db.expire_all()
    return db.get(Job, job_id), out.get("cached", False)
