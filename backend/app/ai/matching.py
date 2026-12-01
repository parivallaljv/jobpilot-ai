"""Deterministic match scoring (no LLM). Weights: skills 40, experience 20, role 15, location/mode 10,
responsibilities 10, preferred skills 5."""
import re
from dataclasses import dataclass

from app.config import settings
from app.schemas.ai import JobRequirements
from app.schemas.profile import Preferences, ProfileData

WEIGHTS = {"skills": 40, "experience": 20, "role": 15, "location_mode": 10, "responsibilities": 10, "preferred": 5}
ALIASES = {
    "js": "javascript", "reactjs": "react", "react.js": "react", "nextjs": "next.js", "node": "node.js",
    "nodejs": "node.js", "postgres": "postgresql", "k8s": "kubernetes", "gcp": "google cloud",
    "llms": "llm", "large language models": "llm", "genai": "generative ai", "gen ai": "generative ai",
    "rest": "rest apis", "rest api": "rest apis", "restful apis": "rest apis", "ml": "machine learning",
    "retrieval augmented generation": "rag", "retrieval-augmented generation": "rag", "fast api": "fastapi",
    "ts": "typescript", "py": "python", "amazon web services": "aws", "tailwindcss": "tailwind css",
}
STOP = {"with", "and", "the", "for", "that", "this", "from", "into", "using", "your", "work", "team", "build",
        "have", "will", "able", "such", "across", "other", "their", "our", "you", "are"}
TITLE_SYN = {"developer": "engineer", "swe": "engineer", "programmer": "engineer"}


def norm_skill(s: str) -> str:
    s = re.sub(r"\s+", " ", s.strip().lower())
    return ALIASES.get(s, s)


def _tokens(s: str, drop_stop: bool = False) -> set[str]:
    toks = {TITLE_SYN.get(t, t) for t in re.findall(r"[a-z0-9+#.]+", s.lower())}
    return {t for t in toks if len(t) > 3 and t not in STOP} if drop_stop else toks


@dataclass
class MatchResult:
    score: float
    breakdown: dict
    matched: list[str]
    missing: list[str]
    matched_preferred: list[str]
    missing_preferred: list[str]
    recommendation: str


def recommendation(score: float) -> str:
    if score >= settings.threshold_priority:
        return "priority"
    if score >= settings.threshold_recommended:
        return "recommended"
    if score >= settings.threshold_normal:
        return "normal"
    return "low"


def profile_skill_set(p: ProfileData) -> set[str]:
    return {norm_skill(s) for s in p.skills} | {norm_skill(s) for pr in p.projects for s in pr.skills}


def _split_skills(required: list[str], have: set[str]) -> tuple[list[str], list[str]]:
    matched = [s for s in required if norm_skill(s) in have]
    return matched, [s for s in required if norm_skill(s) not in have]


def _role_ratio(title: str, roles: list[str]) -> float:
    if not roles:
        return 0.5
    t = _tokens(title)
    best = 0.0
    for r in roles:
        rt = _tokens(r)
        if rt:
            best = max(best, len(t & rt) / len(rt))
    return best


def _location_mode_ratio(req: JobRequirements, loc: str, mode: str, prefs: Preferences) -> float:
    job_mode = (mode or req.work_mode).lower()
    job_loc = (loc or req.location).lower()
    if job_mode == "remote":
        loc_r = 1.0
    elif not prefs.preferred_locations:
        loc_r = 1.0
    elif not job_loc:
        loc_r = 0.5
    else:
        loc_r = 1.0 if any(pl.lower() in job_loc or job_loc in pl.lower() for pl in prefs.preferred_locations) else 0.0
    if not prefs.work_modes:
        mode_r = 1.0
    elif not job_mode:
        mode_r = 0.5
    else:
        mode_r = 1.0 if job_mode in [m.lower() for m in prefs.work_modes] else 0.0
    return 0.6 * loc_r + 0.4 * mode_r


def _responsibility_ratio(resp: list[str], context: list[str]) -> float:
    if not resp:
        return 0.5
    corpus = _tokens(" ".join(context), drop_stop=True)
    if not corpus:
        return 0.0
    covered = 0
    for r in resp:
        toks = _tokens(r, drop_stop=True)
        if toks and len(toks & corpus) / len(toks) >= 0.4:
            covered += 1
    return covered / len(resp)


def score_job(req: JobRequirements, profile: ProfileData, prefs: Preferences, context: list[str],
              job_title: str = "", location: str = "", work_mode: str = "") -> MatchResult:
    have = profile_skill_set(profile)
    matched, missing = _split_skills(req.required_skills, have)
    pref_matched, pref_missing = _split_skills(req.preferred_skills, have)

    ratios = {
        "skills": len(matched) / len(req.required_skills) if req.required_skills else 0.5,
        "experience": 1.0 if not req.experience_min else min(1.0, profile.experience_years / req.experience_min),
        "role": _role_ratio(job_title or req.job_title, prefs.preferred_roles),
        "location_mode": _location_mode_ratio(req, location, work_mode, prefs),
        "responsibilities": _responsibility_ratio(req.responsibilities, context),
        "preferred": len(pref_matched) / len(req.preferred_skills) if req.preferred_skills else 0.5,
    }
    ratios["preferred"] = ratios["preferred"]
    points = {"skills": ratios["skills"], "experience": ratios["experience"], "role": ratios["role"],
              "location_mode": ratios["location_mode"], "responsibilities": ratios["responsibilities"],
              "preferred": ratios["preferred"]}
    breakdown = {k: {"ratio": round(r, 2), "points": round(r * WEIGHTS[k], 1), "max": WEIGHTS[k]} for k, r in points.items()}
    score = round(sum(v["points"] for v in breakdown.values()), 1)
    return MatchResult(score, breakdown, matched, missing, pref_matched, pref_missing, recommendation(score))


def template_explanation(job_title: str, m: MatchResult) -> str:
    parts = [f"{m.score:.0f}/100 ({m.recommendation}) for {job_title}."]
    if m.matched:
        parts.append(f"Matched skills: {', '.join(m.matched)}.")
    if m.missing:
        parts.append(f"Missing: {', '.join(m.missing)}.")
    weak = [k for k, v in m.breakdown.items() if v["ratio"] < 0.5]
    if weak:
        parts.append(f"Weak areas: {', '.join(weak)}.")
    return " ".join(parts)
