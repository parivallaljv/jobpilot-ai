from app.ai import rag
from app.ai.matching import norm_skill, score_job
from app.schemas.ai import JobRequirements
from app.schemas.profile import Experience, Preferences, ProfileData, Project

PROFILE = ProfileData(
    name="T", summary="Full stack developer", skills=["Python", "FastAPI", "React", "AWS", "RAG", "PostgreSQL"],
    experience_years=3.5,
    experience=[Experience(company="Acme", title="Software Engineer", start="2022", end="now",
                           highlights=["Built REST APIs with FastAPI", "Deployed services on AWS"])],
    projects=[Project(name="Docent", description="Learning platform using retrieval augmented generation with PDF chunking and embeddings",
                      skills=["RAG", "Python"])],
)
PREFS = Preferences(preferred_roles=["AI Engineer", "Full Stack Developer"], preferred_locations=["Bengaluru"], work_modes=["hybrid", "remote"])


def test_chunking_is_section_aware():
    chunks = rag.chunks_from_profile(PROFILE)
    assert {c.section for c in chunks} == {"skills", "experience", "project"}
    proj = next(c for c in chunks if c.section == "project")
    assert "RAG" in proj.skills


def test_long_block_split_with_overlap():
    long = ProfileData(projects=[Project(name="Big", description="word " * 2000)])
    assert len(rag.chunks_from_profile(long)) > 1


def test_index_is_incremental_and_retrieves(isolated_rag):
    r1 = rag.index_profile(PROFILE)
    assert r1["added"] == r1["total"] == 3
    embedded = isolated_rag.calls
    assert rag.index_profile(PROFILE)["added"] == 0 and isolated_rag.calls == embedded  # no re-embedding
    edited = PROFILE.model_copy(deep=True)
    edited.projects[0].description += " Added reranking."
    r3 = rag.index_profile(edited)
    assert r3["added"] == 1 and r3["removed"] == 1
    top = rag.retrieve("retrieval augmented generation embeddings chunking", k=2)
    assert top[0]["section"] == "project"


def test_retrieve_empty_store():
    assert rag.retrieve("anything") == []


def test_skill_aliases():
    assert norm_skill("ReactJS") == "react" and norm_skill(" Retrieval Augmented Generation ") == "rag"


def req(**kw):
    base = dict(job_title="AI Engineer", required_skills=["Python", "FastAPI", "RAG", "Kubernetes"],
                preferred_skills=["AWS"], experience_min=3, location="Bengaluru", work_mode="hybrid",
                responsibilities=["Build retrieval pipelines with embeddings", "Deploy services on AWS"])
    return JobRequirements(**{**base, **kw})


def test_strong_vs_irrelevant_scores():
    ctx = [c.text for c in rag.chunks_from_profile(PROFILE)]
    strong = score_job(req(), PROFILE, PREFS, ctx)
    assert strong.matched == ["Python", "FastAPI", "RAG"] and strong.missing == ["Kubernetes"]
    assert strong.score >= 70 and sum(v["points"] for v in strong.breakdown.values()) == strong.score
    bad = score_job(req(job_title="Embedded C Developer", required_skills=["C", "RTOS", "Verilog"], preferred_skills=[],
                        experience_min=8, location="Berlin", work_mode="onsite", responsibilities=["Write firmware drivers"]),
                    PROFILE, PREFS, ctx)
    assert bad.score < 40 and bad.recommendation == "low"
    assert strong.score > bad.score


def test_remote_ignores_location():
    r = score_job(req(location="Mars", work_mode="remote"), PROFILE, PREFS, [])
    assert r.breakdown["location_mode"]["ratio"] == 1.0


def test_unknown_fields_are_neutral():
    r = score_job(JobRequirements(), PROFILE, Preferences(), [])
    assert 0 < r.score < 100
