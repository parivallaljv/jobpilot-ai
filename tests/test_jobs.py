import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.schemas.job import JobBasics
from app.services import job_service as svc

llm_calls = []
JD = "We are hiring a Python developer to build FastAPI services and RAG pipelines on AWS. " * 3


def fake_structured(db, task, prompt, variables, schema, **kw):
    llm_calls.append(task)
    return JobBasics(title="AI Engineer", company="Acme Technologies Pvt Ltd", location="Bengaluru", work_mode="hybrid", experience_min=3)


@pytest.fixture
def client(monkeypatch):
    llm_calls.clear()
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(eng)
    Session = sessionmaker(eng, expire_on_commit=False)

    def override():
        with Session() as s:
            yield s

    app.dependency_overrides[get_db] = override
    monkeypatch.setattr(svc, "run_structured", fake_structured)
    c = TestClient(app)
    c.headers["Authorization"] = "Bearer " + c.post("/auth/login", json={"password": "change-me"}).json()["access_token"]
    return c


def job(**kw):
    return {"title": "Full Stack Developer", "company": "Example Inc", "description": JD, "location": "Chennai", **kw}


def test_dedupe_normalization():
    assert svc.dedupe_key("Example Technologies Pvt. Ltd.", "AI Engineer (Remote)", "Bengaluru") == svc.dedupe_key(
        "example inc", "ai engineer", "bengaluru")
    assert svc.normalize_url("HTTPS://X.com/jobs/1/?utm=a#f") == "https://x.com/jobs/1"


def test_duplicate_returns_canonical(client):
    a = client.post("/jobs", json=job()).json()
    b = client.post("/jobs", json=job(company="EXAMPLE Pvt Ltd", title="full stack developer")).json()
    assert not a["duplicate"] and b["duplicate"] and a["job"]["id"] == b["job"]["id"]
    assert len(client.get("/jobs").json()) == 1


def test_from_text_uses_llm_and_dedupes(client):
    r = client.post("/jobs/from-text", json={"description": JD}).json()
    assert r["job"]["title"] == "AI Engineer" and r["job"]["work_mode"] == "hybrid"
    assert client.post("/jobs/from-text", json={"description": JD}).json()["duplicate"]


def test_import_url_and_cached_url_skips_fetch(client, monkeypatch):
    fetched = []
    monkeypatch.setattr(svc, "fetch_page_text", lambda u: fetched.append(u) or JD)
    r = client.post("/jobs/import-url", json={"url": "https://x.com/jobs/1?ref=a"}).json()
    assert r["job"]["source"] == "url" and not r["duplicate"]
    r2 = client.post("/jobs/import-url", json={"url": "https://x.com/jobs/1/"}).json()
    assert r2["duplicate"] and len(fetched) == 1 and llm_calls == ["job_basics"]


@pytest.mark.parametrize("url", ["file:///etc/passwd", "http://127.0.0.1/x", "http://localhost:8000/"])
def test_ssrf_blocked(url):
    with pytest.raises(svc.JobImportError):
        svc.fetch_page_text(url)


def test_filters(client):
    client.post("/jobs", json=job(title="Backend Dev", company="A", location="Chennai", work_mode="remote", experience_min=2, salary_min=20))
    client.post("/jobs", json=job(title="Staff Eng", company="B", location="Bengaluru", work_mode="onsite", experience_min=8))
    ids = lambda **p: [j["title"] for j in client.get("/jobs", params=p).json()]
    assert ids(location="chenn") == ["Backend Dev"]
    assert ids(max_experience=4) == ["Backend Dev"]
    assert ids(work_mode="onsite") == ["Staff Eng"]
    assert ids(min_salary=10) == ["Backend Dev", "Staff Eng"] or set(ids(min_salary=10)) == {"Backend Dev", "Staff Eng"}
    assert ids(q="rag") and not ids(q="nonexistent-xyz")


def test_get_delete_404(client):
    jid = client.post("/jobs", json=job()).json()["job"]["id"]
    assert client.get(f"/jobs/{jid}").status_code == 200
    assert client.delete(f"/jobs/{jid}").status_code == 204
    assert client.get(f"/jobs/{jid}").status_code == 404


def test_requires_auth():
    assert TestClient(app).get("/jobs").status_code == 401
