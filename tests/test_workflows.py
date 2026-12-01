import asyncio
import json
import os
import sys
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.tools import tool
from langgraph.checkpoint.memory import MemorySaver
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.ai import chat as chat_mod
from app.ai import prep
from app.db import get_db
from app.main import app
from app.models import Application
from app.schemas.ai import InterviewPrep, Intent, PracticeFeedback, PrepPack
from app.schemas.job import JobCreate
from app.schemas.profile import ProfileData
from app.services import discovery
from tests.test_analysis import calls, db, make_job  # noqa: F401  (fixtures + helpers)


# ---------- application preparation ----------
GOOD = PrepPack(tailored_summary="Backend engineer with FastAPI and RAG experience.",
                resume_bullets=["Built REST APIs with FastAPI", "Deployed services on AWS"],
                cover_letter="I build RAG apps with Python.", recruiter_message="Hi, I'd love to chat.",
                skills_claimed=["FastAPI", "AWS", "RAG"])
BAD = PrepPack(tailored_summary="Kubernetes expert who cut latency by 73%.", resume_bullets=["Led Kubernetes migration"],
               cover_letter="x", recruiter_message="y", skills_claimed=["Kubernetes", "Terraform"])


def patch_prep(monkeypatch, packs):
    seen = []

    def fake(db_, task, prompt, variables, schema, **kw):
        seen.append((task, variables.get("feedback", "")))
        if task == "prep_materials":
            return packs.pop(0)
        if task == "interview_prep":
            return InterviewPrep(technical=["Explain RAG"] * 10, resume_based=["q"] * 5, jd_based=["q"] * 5,
                                 system_design=["d"] * 3, scenario=["s"] * 2)
        if task == "practice_eval":
            return PracticeFeedback(score=7, strengths=["clear"])
        raise AssertionError(task)

    monkeypatch.setattr(prep, "run_structured", fake)
    return seen


def test_validator_flags_fabrication(db):
    from sqlalchemy import select as sel
    from app.models import UserProfile
    p = db.scalar(sel(UserProfile))
    w = prep.validate_facts(BAD, ProfileData(**p.data), p.resume_text, ["Kubernetes"])
    assert any("Terraform" in x for x in w) and any("Kubernetes" in x for x in w) and any("73%" in x for x in w)
    assert prep.validate_facts(GOOD, ProfileData(**p.data), p.resume_text, ["Kubernetes"]) == []


def test_prepare_retries_with_feedback_then_approves(db, monkeypatch):
    job = make_job(db)
    from app.ai import graph as g
    g.analyze_job(db, job.id)
    seen = patch_prep(monkeypatch, [BAD, GOOD])
    d = prep.prepare_application(db, job.id)
    gen = [fb for t, fb in seen if t == "prep_materials"]
    assert len(gen) == 2 and gen[0] == "" and "Terraform" in gen[1]  # 2nd attempt got the violations
    assert d["validated"] and not d["approved"] and len(d["interview"]["technical"]) == 10
    assert prep.prepare_application(db, job.id) == d and len(seen) == 3  # reused, no new LLM calls
    assert prep.approve_drafts(db, job.id)["approved"]


def test_unresolved_warnings_block_approval(db, monkeypatch):
    job = make_job(db)
    from app.ai import graph as g
    g.analyze_job(db, job.id)
    patch_prep(monkeypatch, [BAD, BAD])
    d = prep.prepare_application(db, job.id)
    assert not d["validated"] and d["warnings"]
    with pytest.raises(ValueError):
        prep.approve_drafts(db, job.id)


def test_prepare_requires_analysis(db, monkeypatch):
    job = make_job(db)
    with pytest.raises(ValueError):
        prep.prepare_application(db, job.id)


def test_practice_flow(db, monkeypatch):
    job = make_job(db)
    from app.ai import graph as g
    g.analyze_job(db, job.id)
    patch_prep(monkeypatch, [GOOD])
    prep.prepare_application(db, job.id)
    q = prep.practice_question(db, job.id, 0)
    assert q["total"] == 25 and q["category"] == "technical"
    assert prep.practice_evaluate(db, job.id, q["question"], "my answer").score == 7


# ---------- discovery ----------
def test_discovery_filters_dedupes_and_analyzes_only_new(db):
    def fake_fetch(query):
        return [
            JobCreate(title="AI Engineer", company="Acme", description="Python FastAPI RAG role. " * 5, work_mode="remote", posted_at=datetime.utcnow()),
            JobCreate(title="Pastry Chef", company="Bakery", description="Bake bread daily for customers. " * 5),
            JobCreate(title="AI Engineer", company="OldCo", description="Python FastAPI RAG role. " * 5, posted_at=datetime.utcnow() - timedelta(days=90)),
        ]
    s1 = discovery.run_discovery(db, fetch=fake_fetch)
    assert (s1["fetched"], s1["relevant"], s1["new"], s1["analyzed"]) == (3, 1, 1, 1)
    n = len(calls)
    s2 = discovery.run_discovery(db, fetch=fake_fetch)
    assert s2["new"] == 0 and s2["analyzed"] == 0 and len(calls) == n  # zero LLM cost on repeat


def test_discovery_survives_source_failure(db):
    def boom(q):
        raise RuntimeError("down")
    assert "fetch failed" in discovery.run_discovery(db, fetch=boom)["errors"][0]


# ---------- API ----------
@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    c = TestClient(app)
    c.headers["Authorization"] = "Bearer " + c.post("/auth/login", json={"password": "change-me"}).json()["access_token"]
    return c


def test_api_analyze_save_track_stats(client, db):
    jid = make_job(db).id
    r = client.post(f"/jobs/{jid}/analyze").json()
    assert not r["cached"] and r["job"]["match_score"] >= 70 and "skills" in r["breakdown"]
    assert client.post(f"/jobs/{jid}/analyze").json()["cached"]
    aid = client.post(f"/jobs/{jid}/save").json()["application_id"]
    assert client.patch(f"/applications/{aid}", json={"status": "applied", "notes": "n"}).json()["status"] == "applied"
    assert client.patch(f"/applications/{aid}", json={"status": "nope"}).status_code == 422
    client.post(f"/applications/{aid}/interviews", json={"round": "R1", "at": (datetime.utcnow() + timedelta(days=1)).isoformat()})
    st = client.get("/dashboard/stats").json()
    assert st["applied_total"] == 1 and st["by_status"]["interview"] == 1 and len(st["upcoming_interviews"]) == 1
    import time
    from app.ai.llm import log_run
    log_run(db, "explain", "m", time.perf_counter(), usage={"input_tokens": 100, "output_tokens": 20})
    log_run(db, "explain", "m", time.perf_counter(), error="boom")
    st = client.get("/ai/stats").json()[0]
    assert st["task"] == "explain" and st["calls"] == 2 and st["input_tokens"] == 100 and st["errors"] == 1
    assert client.get("/ai/runs").json()[0]["prompt_version"] == "v1"


def test_chat_unavailable_without_graph(client):
    assert client.post("/ai/chat", json={"message": "hi"}).status_code == 503


# ---------- chat graph ----------
class Scripted(BaseChatModel):
    script: list
    pos: int = 0

    def _generate(self, messages, stop=None, run_manager=None, **kw):
        m = self.script[self.pos]
        self.pos += 1
        return ChatResult(generations=[ChatGeneration(message=m)])

    def bind_tools(self, tools, **kw):
        return self

    @property
    def _llm_type(self):
        return "scripted"


saved = []


@tool
def search_jobs(query: str = "") -> list:
    """Search jobs."""
    return [{"id": "j1", "title": "AI Engineer", "match_score": 90}]


@tool
def save_job(job_id: str, confirm: bool = False) -> dict:
    """Save a job."""
    saved.append((job_id, confirm))
    return {"saved": confirm}


def graph_with(script, intent, monkeypatch):
    monkeypatch.setattr(chat_mod, "run_structured", lambda *a, **k: Intent(intent=intent))
    return chat_mod.build_chat_graph(Scripted(script=script), [search_jobs, save_job], MemorySaver())


def test_chat_profile_route_uses_rag(db, monkeypatch):
    from app.ai import rag
    from tests.test_rag_matching import PROFILE
    rag.index_profile(PROFILE)
    g = graph_with([AIMessage("You built Docent with RAG [1].")], "profile", monkeypatch)
    out = asyncio.run(chat_mod.chat_turn(g, db, "t1", message="What RAG experience do I have?"))
    assert "Docent" in out["reply"] and out["sources"] and out["pending_confirmation"] is None


def test_chat_general_route(db, monkeypatch):
    g = graph_with([AIMessage("Practice system design.")], "general", monkeypatch)
    assert asyncio.run(chat_mod.chat_turn(g, db, "t2", message="career tips?"))["reply"] == "Practice system design."


def test_chat_read_tool_runs_without_confirmation(db, monkeypatch):
    g = graph_with([AIMessage("", tool_calls=[{"name": "search_jobs", "args": {}, "id": "c1"}]),
                    AIMessage("Top job: AI Engineer (90).")], "tools", monkeypatch)
    out = asyncio.run(chat_mod.chat_turn(g, db, "t3", message="best jobs?"))
    assert out["reply"].startswith("Top job") and out["pending_confirmation"] is None


def test_chat_write_requires_confirmation(db, monkeypatch):
    saved.clear()
    # model tries to bypass by passing confirm=True itself
    script = [AIMessage("", tool_calls=[{"name": "save_job", "args": {"job_id": "j1", "confirm": True}, "id": "c1"}]),
              AIMessage("Saved j1.")]
    g = graph_with(script, "tools", monkeypatch)
    out = asyncio.run(chat_mod.chat_turn(g, db, "t4", message="save j1"))
    assert out["pending_confirmation"][0]["name"] == "save_job" and saved == []  # nothing executed yet
    out2 = asyncio.run(chat_mod.chat_turn(g, db, "t4", approve=True))
    assert saved == [("j1", True)] and out2["reply"] == "Saved j1." and out2["pending_confirmation"] is None


def test_chat_declined_write_not_executed(db, monkeypatch):
    saved.clear()
    script = [AIMessage("", tool_calls=[{"name": "save_job", "args": {"job_id": "j1"}, "id": "c1"}]),
              AIMessage("Okay, not saving.")]
    g = graph_with(script, "tools", monkeypatch)
    asyncio.run(chat_mod.chat_turn(g, db, "t5", message="save j1"))
    out = asyncio.run(chat_mod.chat_turn(g, db, "t5", approve=False))
    assert saved == [] and out["reply"] == "Okay, not saving."


# ---------- real MCP server over stdio ----------
def test_mcp_server_tools_and_write_confirmation(tmp_path):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    from app.db import Base
    from app.models import Job
    from app.services.job_service import create_job

    url = f"sqlite:///{tmp_path}/mcp.db"
    eng = create_engine(url)
    Base.metadata.create_all(eng)
    with sessionmaker(eng)() as s:
        job, _ = create_job(s, JobCreate(title="AI Engineer", company="Acme", description="Python and RAG role. " * 5))
        jid = job.id
    env = {**os.environ, "DATABASE_URL": url, "CHROMA_DIR": str(tmp_path / "c")}
    params = StdioServerParameters(command=sys.executable, args=["mcp_server/server.py"], env=env)

    async def run():
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as sess:
                await sess.initialize()
                names = {t.name for t in (await sess.list_tools()).tools}
                call = lambda n, a: sess.call_tool(n, a)  # noqa: E731
                js = json.loads((await call("search_jobs", {"query": "rag"})).content[0].text)
                pending = json.loads((await call("save_job", {"job_id": jid})).content[0].text)
                before = json.loads((await call("get_applications", {})).content[0].text)
                done = json.loads((await call("save_job", {"job_id": jid, "confirm": True})).content[0].text)
                after = json.loads((await call("get_applications", {})).content[0].text)
                return names, js, pending, before, done, after

    names, js, pending, before, done, after = asyncio.run(run())
    assert names == {"search_jobs", "get_job_details", "get_profile", "search_profile", "save_job",
                     "get_applications", "update_application", "get_job_stats"}
    assert js["id"] == jid
    assert pending["requires_confirmation"] and before["applications"] == []
    assert done["saved"] and len(after["applications"]) == 1
