from typing import Literal

from pydantic import BaseModel, Field


class JobRequirements(BaseModel):
    job_title: str = ""
    company: str = ""
    required_skills: list[str] = []
    preferred_skills: list[str] = []
    experience_min: float | None = None
    location: str = ""
    work_mode: str = ""
    responsibilities: list[str] = []


class Explanation(BaseModel):
    explanation: str
    learnable_gaps: list[str] = []


class PrepPack(BaseModel):
    tailored_summary: str = ""
    resume_bullets: list[str] = []
    cover_letter: str = ""
    recruiter_message: str = ""
    skills_claimed: list[str] = []


class InterviewPrep(BaseModel):
    technical: list[str] = []
    resume_based: list[str] = []
    jd_based: list[str] = []
    system_design: list[str] = []
    scenario: list[str] = []


class PracticeFeedback(BaseModel):
    score: int = Field(ge=0, le=10)
    strengths: list[str] = []
    improvements: list[str] = []
    ideal_points: list[str] = []


class Intent(BaseModel):
    intent: Literal["profile", "tools", "general"]
