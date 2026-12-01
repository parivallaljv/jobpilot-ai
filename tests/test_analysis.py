import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.ai import graph as g
from app.ai import rag
from app.api.auth import get_owner
from app.db import Base
from app.models import AIRun, Job, UserProfile
from app.schemas.ai import Explanation, JobRequirements
from app.schemas.job import JobCreate
from app.services import application_service as apps
from app.services import job_service as js
from tests.test_rag_matching import PREFS, PROFILE

calls = []


@pytest.fixture
def db(monkeypatch):
    calls.clear()
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(eng)
    s = sessionmaker(eng, expire_on_commit=False)()
    user = get_owner(s)
    p = s.scalar(select(UserProfile))
    p.data, p.skills, p.experience_years, p.version = PROFILE.model_dump(), PROFILE.skills, 3.5, 2
    p.preferred_roles, p.preferred_locations, p.work_modes = PREFS.preferred_roles, PREFS.preferred_locations, PREFS.work_modes
    s.commit()
    rag.index_profile(PROFILE)

    def fake(db_, task, prompt, variables, schema, **kw):
        calls.append(task)
        if task == "job_requirements":
            return JobRequirements(job_title="AI Engineer", required_skills=["Python", "FastAPI", "RAG", "Kubernetes"],
                                   preferred_skills=["AWS"], experience_min=3, location="Bengaluru", work_mode="hybrid",
                                   responsibilities=["Build retrieval pipelines with embeddings"])
        if task == "explain":
            return Explanation(explanation="LLM explanation")
        raise AssertionError(task)

    monkeypatch.setattr(g, "run_structured", fake)
    s.user = user
    return s


def make_job(db, title="AI Engineer", company="Acme", desc="Build RAG apps with Python and FastAPI. " * 5):
    job, _ = js.create_job(db, JobCreate(title=title, company=company, description=desc, location="Bengaluru", work_mode="hybrid"))
    return job


def test_analysis_scores_explains_and_caches(db):
    job = make_job(db)
    j, cached = g.analyze_job(db, job.id)
    assert not cached and j.match_score >= 70 and j.matched_skills == ["Python", "FastAPI", "RAG"]
    assert j.missing_skills == ["Kubernetes"] and j.match_explanation == "LLM explanation"
    assert calls == ["job_requirements", "explain"]
    j2, cached2 = g.analyze_job(db, job.id)
    assert cached2 and calls == ["job_requirements", "explain"]  # reused: zero new LLM calls


def test_profile_change_rescores_without_re_extracting(db):
    job = make_job(db)
    g.analyze_job(db, job.id)
    db.scalar(select(UserProfile)).version = 3
    db.commit()
    g.analyze_job(db, job.id)
    assert calls == ["job_requirements", "explain", "explain"]  # extraction reused, explanation redone


def test_force_reanalysis(db):
    job = make_job(db)
    g.analyze_job(db, job.id)
    g.analyze_job(db, job.id, force=True)
    assert calls.count("job_requirements") == 2


def test_low_score_skips_explanation_llm(db, monkeypatch):
    job = make_job(db, title="Embedded C Developer")
    orig = g.run_structured

    def low(db_, task, *a, **kw):
        if task == "job_requirements":
            calls.append(task)
            return JobRequirements(job_title="Embedded C Developer", required_skills=["C", "Verilog"], experience_min=9,
                                   location="Berlin", work_mode="onsite")
        return orig(db_, task, *a, **kw)

    monkeypatch.setattr(g, "run_structured", low)
    j, _ = g.analyze_job(db, job.id)
    assert j.recommendation == "low" and "explain" not in calls and j.match_explanation


def test_explanation_failure_falls_back(db, monkeypatch):
    job = make_job(db)
    orig = g.run_structured

    def flaky(db_, task, *a, **kw):
        if task == "explain":
            raise RuntimeError("LLM down")
        return orig(db_, task, *a, **kw)

    monkeypatch.setattr(g, "run_structured", flaky)
    j, _ = g.analyze_job(db, job.id)
    assert j.match_score and "Matched skills" in j.match_explanation


def test_application_lifecycle_and_stats(db):
    job = make_job(db)
    app, created = apps.save_job(db, db.user, job.id)
    assert created and not apps.save_job(db, db.user, job.id)[1]
    apps.update_application(db, app.id, status="applied", notes="via referral")
    apps.add_interview(db, app.id, "Technical", None)
    with pytest.raises(apps.AppError):
        apps.update_application(db, app.id, status="bogus")
    s = apps.stats(db)
    assert s["applied_total"] == 1 and s["interview_rate_pct"] == 100.0 and s["by_status"]["interview"] == 1
    apps.update_application(db, app.id, status="rejected")
    assert apps.stats(db)["interview_rate_pct"] == 100.0  # history preserved
