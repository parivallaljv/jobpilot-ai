import io

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.schemas.profile import ProfileData
from app.services import profile_service as svc

calls = []


def fake_run_structured(db, task, prompt, variables, schema, **kw):
    calls.append(task)
    return ProfileData(name="Test", skills=["Python", "FastAPI"], experience_years=3)


@pytest.fixture
def client(monkeypatch):
    calls.clear()
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(eng)
    Session = sessionmaker(eng, expire_on_commit=False)

    def override():
        with Session() as s:
            yield s

    app.dependency_overrides[get_db] = override
    monkeypatch.setattr(svc, "run_structured", fake_run_structured)
    monkeypatch.setattr(svc, "extract_pdf_text", lambda b: "resume text " * 10 + b.decode(errors="ignore")[:5])
    c = TestClient(app)
    tok = c.post("/auth/login", json={"password": "change-me"}).json()["access_token"]
    c.headers["Authorization"] = f"Bearer {tok}"
    return c


def upload(c, content=b"%PDF-a", name="cv.pdf"):
    return c.post("/profile/resume", files={"file": (name, content, "application/pdf")})


def test_upload_extracts_profile(client):
    r = upload(client)
    assert r.status_code == 200 and not r.json()["reused"]
    p = client.get("/profile").json()
    assert p["data"]["skills"] == ["Python", "FastAPI"] and p["has_resume"] and p["version"] == 2


def test_duplicate_resume_skips_llm(client):
    upload(client)
    r = upload(client)
    assert r.json()["reused"] and calls == ["profile_extract"]


def test_rejects_non_pdf(client):
    assert upload(client, name="cv.txt").status_code == 400


def test_edit_bumps_version_only_on_change(client):
    upload(client)
    p = client.get("/profile").json()
    same = client.put("/profile", json={"data": p["data"]}).json()
    assert same["version"] == p["version"]
    p["data"]["skills"].append("AWS")
    new = client.put("/profile", json={"data": p["data"], "preferences": {"preferred_roles": ["AI Engineer"]}}).json()
    assert new["version"] == p["version"] + 1 and "AWS" in new["data"]["skills"]
    assert new["preferences"]["preferred_roles"] == ["AI Engineer"]


def test_real_pdf_without_text_rejected():
    buf = io.BytesIO()
    w = PdfWriter()
    w.add_blank_page(100, 100)
    w.write(buf)
    with pytest.raises(svc.ResumeError):
        svc.extract_pdf_text(buf.getvalue())


def test_resync_rebuilds_empty_vector_store(client):
    from app.ai import rag

    pdf = io.BytesIO()
    w = PdfWriter(); w.add_blank_page(100, 100); w.write(pdf)
    client.post("/profile/resume", files={"file": ("r.pdf", pdf.getvalue(), "application/pdf")})
    col = rag._collection()
    col.delete(ids=col.get()["ids"])  # simulate ephemeral disk wipe on a free host
    assert col.count() == 0
    sess = next(app.dependency_overrides[get_db]())
    assert svc.resync_vectors(sess) == 1
    assert rag._collection().count() > 0
