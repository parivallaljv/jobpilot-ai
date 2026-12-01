"""JobPilot MCP server (stdio). Thin wrappers over backend services; write tools require confirm=True."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from mcp.server.fastmcp import FastMCP  # noqa: E402

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.services import assistant_tools as t  # noqa: E402

mcp = FastMCP("jobpilot")
Base.metadata.create_all(engine)


@mcp.tool()
def search_jobs(query: str = "", location: str = "", min_score: float | None = None, sort: str = "score", limit: int = 10) -> list[dict]:
    """Search stored jobs. sort is 'score' (best match) or 'newest'. Returns compact job summaries."""
    with SessionLocal() as db:
        return t.search_jobs(db, query, location, min_score, sort, limit)


@mcp.tool()
def get_job_details(job_id: str) -> dict:
    """Get full details, skill match and explanation for one job."""
    with SessionLocal() as db:
        return t.get_job_details(db, job_id)


@mcp.tool()
def get_profile() -> dict:
    """Get the user's structured profile and job preferences."""
    with SessionLocal() as db:
        return t.get_profile(db)


@mcp.tool()
def search_profile(query: str, k: int = 5) -> list[dict]:
    """Semantic search over the user's resume/project knowledge base."""
    return t.search_profile(query, k)


@mcp.tool()
def save_job(job_id: str, confirm: bool = False) -> dict:
    """WRITE: shortlist a job. Does nothing unless confirm=True (the user must approve)."""
    with SessionLocal() as db:
        return t.save_job(db, job_id, confirm)


@mcp.tool()
def get_applications(status: str = "") -> dict:
    """List tracked applications (optionally by status) and upcoming interviews."""
    with SessionLocal() as db:
        return t.get_applications(db, status)


@mcp.tool()
def update_application(application_id: str, status: str = "", notes: str = "", confirm: bool = False) -> dict:
    """WRITE: change an application's status (discovered, shortlisted, applied, assessment, interview, offer, rejected) or notes. Needs confirm=True."""
    with SessionLocal() as db:
        return t.update_application(db, application_id, status, notes, confirm)


@mcp.tool()
def get_job_stats() -> dict:
    """Job-search analytics: counts per status, response/interview rates, most common missing skills."""
    with SessionLocal() as db:
        return t.get_job_stats(db)


if __name__ == "__main__":
    mcp.run()
