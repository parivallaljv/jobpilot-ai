"""Remotive public API (remote jobs). Terms: link back to the listing URL and credit Remotive as source;
rate-limit friendly: scheduled runs make ONE request, filtering happens locally."""
import html
import re
from datetime import datetime

import httpx

from app.schemas.job import JobCreate

API = "https://remotive.com/api/remote-jobs"


def _text(raw_html: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", raw_html))).strip()


def _parse(item: dict) -> JobCreate | None:
    desc = _text(item.get("description", ""))[:20_000]
    if len(desc) < 20 or not item.get("title"):
        return None
    try:
        posted = datetime.fromisoformat(item["publication_date"]) if item.get("publication_date") else None
    except ValueError:
        posted = None
    return JobCreate(
        title=item["title"].strip()[:255], company=(item.get("company_name") or "Unknown").strip()[:255],
        description=desc, location=(item.get("candidate_required_location") or "")[:255], work_mode="remote",
        source_url=item.get("url", ""), posted_at=posted,
    )


def fetch_jobs(query: str | None = None, limit: int = 100) -> list[JobCreate]:
    params = {"search": query, "limit": limit} if query else {"category": "software-dev", "limit": limit}
    r = httpx.get(API, params=params, timeout=20, headers={"User-Agent": "JobPilot/0.1"})
    r.raise_for_status()
    return [j for item in r.json().get("jobs", []) if (j := _parse(item))]
