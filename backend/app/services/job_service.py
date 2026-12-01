import hashlib
import ipaddress
import re
import socket
from datetime import datetime
from urllib.parse import urlsplit, urlunsplit

import httpx
import trafilatura
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.ai.llm import run_structured
from app.ai.prompts import JOB_BASICS
from app.models import Job
from app.schemas.job import JobBasics, JobCreate

LEGAL_SUFFIX = re.compile(r"\b(pvt|private|ltd|limited|inc|incorporated|llc|llp|corp|corporation|co|technologies|technology)\b")
MAX_FETCH_BYTES = 2_000_000
EXTRACT_CHARS = 6_000  # only the head of a posting is needed for basics -> token saving


class JobImportError(ValueError):
    pass


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", s.lower())).strip()


def normalize_company(s: str) -> str:
    return _norm(LEGAL_SUFFIX.sub(" ", _norm(s)))


def normalize_title(s: str) -> str:
    return _norm(re.sub(r"\([^)]*\)", " ", s))


def normalize_url(url: str) -> str:
    if not url:
        return ""
    p = urlsplit(url.strip())
    return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path.rstrip("/"), "", ""))


def dedupe_key(company: str, title: str, location: str = "") -> str:
    raw = f"{normalize_company(company)}|{normalize_title(title)}|{_norm(location)}"
    return hashlib.sha256(raw.encode()).hexdigest()


def find_duplicate(db: Session, key: str, url: str) -> Job | None:
    cond = [Job.dedupe_key == key]
    if url:
        cond.append(Job.source_url == url)
    return db.scalar(select(Job).where(or_(*cond)))


def create_job(db: Session, data: JobCreate, source: str = "manual") -> tuple[Job, bool]:
    """Returns (job, duplicate). Duplicates return the existing canonical record."""
    url = normalize_url(data.source_url)
    key = dedupe_key(data.company, data.title, data.location)
    if existing := find_duplicate(db, key, url):
        return existing, True
    job = Job(
        **data.model_dump(exclude={"source_url"}), source_url=url, source=source, dedupe_key=key,
        required_skills=[],
    )
    db.add(job)
    db.commit()
    return job, False


def create_from_text(db: Session, text: str, source_url: str = "", source: str = "manual") -> tuple[Job, bool]:
    basics = run_structured(db, "job_basics", JOB_BASICS, {"text": text[:EXTRACT_CHARS]}, JobBasics)
    if not basics.title or not basics.company:
        raise JobImportError("Could not identify job title/company; add the job manually with those fields")
    data = JobCreate(
        description=text[:20_000], source_url=source_url,
        **basics.model_dump(exclude_none=True),
    )
    return create_job(db, data, source)


def _assert_public_http(url: str) -> None:
    p = urlsplit(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise JobImportError("Only http(s) URLs are supported")
    try:
        infos = socket.getaddrinfo(p.hostname, None)
    except socket.gaierror:
        raise JobImportError("Could not resolve host")
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise JobImportError("URL points to a non-public address")


def fetch_page_text(url: str) -> str:
    _assert_public_http(url)
    try:
        r = httpx.get(url, timeout=15, follow_redirects=False, headers={"User-Agent": "JobPilot/0.1"})
        r.raise_for_status()
    except httpx.HTTPError as e:
        raise JobImportError(f"Could not fetch URL: {e}")
    text = trafilatura.extract(r.text[:MAX_FETCH_BYTES]) or ""
    if len(text) < 100:
        raise JobImportError("No readable job text found (page may need JavaScript); paste the JD text instead")
    return text


def import_url(db: Session, url: str) -> tuple[Job, bool]:
    norm = normalize_url(url)
    if existing := db.scalar(select(Job).where(Job.source_url == norm)):
        return existing, True  # skip fetch + LLM entirely
    return create_from_text(db, fetch_page_text(url), source_url=url, source="url")


def list_jobs(
    db: Session, *, q: str | None = None, title: str | None = None, company: str | None = None,
    location: str | None = None, work_mode: str | None = None, max_experience: float | None = None,
    min_salary: int | None = None, since: datetime | None = None, min_score: float | None = None,
    sort: str = "newest", limit: int = 50, offset: int = 0,
) -> list[Job]:
    stmt = select(Job)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Job.title.ilike(like), Job.company.ilike(like), Job.description.ilike(like)))
    if title:
        stmt = stmt.where(Job.title.ilike(f"%{title}%"))
    if company:
        stmt = stmt.where(Job.company.ilike(f"%{company}%"))
    if location:
        stmt = stmt.where(Job.location.ilike(f"%{location}%"))
    if work_mode:
        stmt = stmt.where(Job.work_mode == work_mode)
    if max_experience is not None:  # jobs whose minimum requirement fits me (unknown = keep)
        stmt = stmt.where(or_(Job.experience_min.is_(None), Job.experience_min <= max_experience))
    if min_salary is not None:
        stmt = stmt.where(or_(Job.salary_min.is_(None), Job.salary_min >= min_salary))
    if since:
        stmt = stmt.where(Job.discovered_at >= since)
    if min_score is not None:
        stmt = stmt.where(Job.match_score >= min_score)
    order = Job.match_score.desc().nulls_last() if sort == "score" else Job.discovered_at.desc()
    return list(db.scalars(stmt.order_by(order, Job.id).limit(min(limit, 200)).offset(offset)))
