from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class JobBasics(BaseModel):
    """Fields the LLM extracts from a pasted/imported posting."""
    title: str = ""
    company: str = ""
    location: str = ""
    work_mode: str = ""
    experience_min: float | None = None
    salary_min: int | None = None


class JobCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    company: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=20, max_length=20_000)
    location: str = ""
    work_mode: str = ""
    source_url: str = ""
    experience_min: float | None = None
    salary_min: int | None = None
    posted_at: datetime | None = None


class JobTextCreate(BaseModel):
    """Paste only the JD text; title/company/etc. are extracted by the LLM."""
    description: str = Field(min_length=50, max_length=20_000)
    source_url: str = ""


class JobUrlImport(BaseModel):
    url: str


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    title: str
    company: str
    location: str
    work_mode: str
    description: str
    source_url: str
    source: str
    posted_at: datetime | None
    discovered_at: datetime
    salary_min: int | None
    experience_min: float | None
    required_skills: list
    matched_skills: list
    missing_skills: list
    match_score: float | None
    score_breakdown: dict = {}
    requirements: dict = {}
    recommendation: str
    match_explanation: str


class JobCreated(BaseModel):
    job: JobOut
    duplicate: bool
