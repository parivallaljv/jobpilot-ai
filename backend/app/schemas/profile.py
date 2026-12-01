from pydantic import BaseModel, Field


class Experience(BaseModel):
    company: str = ""
    title: str = ""
    start: str = ""
    end: str = ""
    highlights: list[str] = []


class Education(BaseModel):
    institution: str = ""
    degree: str = ""
    year: str = ""


class Project(BaseModel):
    name: str = ""
    description: str = ""
    skills: list[str] = []


class ProfileData(BaseModel):
    """Structured resume content (LLM output + manual edits)."""
    name: str = ""
    summary: str = ""
    skills: list[str] = []
    experience_years: float = Field(0, description="Total years of professional experience")
    experience: list[Experience] = []
    education: list[Education] = []
    projects: list[Project] = []


class Preferences(BaseModel):
    preferred_roles: list[str] = []
    preferred_locations: list[str] = []
    work_modes: list[str] = []  # onsite | hybrid | remote
    min_salary: int | None = None


class ProfileOut(BaseModel):
    data: ProfileData
    preferences: Preferences
    version: int
    has_resume: bool


class ProfileUpdate(BaseModel):
    data: ProfileData | None = None
    preferences: Preferences | None = None
