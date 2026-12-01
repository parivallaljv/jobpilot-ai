"""Live evaluation against the real LLM + embeddings (needs GOOGLE_API_KEY). Costs ~25 fast + 3 strong calls.
Run from repo root:  .venv/bin/python -m tests.eval.run_live
Writes tests/eval/last_run.json and prints a table. Uses throwaway SQLite + Chroma dirs."""
import json
import os
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{tmp}/eval.db"
os.environ["CHROMA_DIR"] = f"{tmp}/chroma"

from sqlalchemy import func, select  # noqa: E402

from app.ai import prep, rag  # noqa: E402
from app.ai.llm import run_structured  # noqa: E402
from app.ai.matching import norm_skill, recommendation, score_job  # noqa: E402
from app.ai.prompts import JOB_REQUIREMENTS, PREP_MATERIALS  # noqa: E402
from app.api.auth import get_owner  # noqa: E402
from app.config import settings  # noqa: E402
from app.db import Base, SessionLocal, engine  # noqa: E402
from app.models import AIRun, UserProfile  # noqa: E402
from app.schemas.ai import JobRequirements, PrepPack  # noqa: E402
from tests.eval.data import JOBS, PREFS, PROFILE, RETRIEVAL, jd_text  # noqa: E402

ORDER = ["low", "normal", "recommended", "priority"]


def prf(pred, gold):
    p, g = {norm_skill(x) for x in pred}, {norm_skill(x) for x in gold}
    tp = len(p & g)
    prec, rec = tp / len(p) if p else 0, tp / len(g) if g else 1
    return prec, rec, (2 * prec * rec / (prec + rec) if prec + rec else 0)


def main():
    if not settings.google_api_key:
        sys.exit("Set GOOGLE_API_KEY in .env first")
    Base.metadata.create_all(engine)
    db = SessionLocal()
    user = get_owner(db)
    p = db.scalar(select(UserProfile))
    p.data, p.skills, p.experience_years = PROFILE.model_dump(), PROFILE.skills, PROFILE.experience_years
    p.resume_text = json.dumps(PROFILE.model_dump())
    db.commit()
    rag.index_profile(PROFILE)
    res = {}

    # 1) retrieval precision@3
    hits = []
    for q, kws in RETRIEVAL:
        top = rag.retrieve(q, k=3)
        hits.append(sum(any(k in c["text"].lower() for k in kws) for c in top) / max(len(top), 1))
    res["retrieval_precision_at_3"] = round(sum(hits) / len(hits), 3)

    # 2) JD extraction + 3) end-to-end band agreement
    f1s, exp_ok, mode_ok, band_exact, band_within = [], 0, 0, 0, 0
    ctx = [c.text for c in rag.chunks_from_profile(PROFILE)]
    for j in JOBS:
        req = run_structured(db, "job_requirements", JOB_REQUIREMENTS, {"text": jd_text(j)}, JobRequirements)
        f1s.append(prf(req.required_skills, j["required"])[2])
        exp_ok += req.experience_min == j["experience_min"]
        mode_ok += req.work_mode.lower() == j["work_mode"]
        m = score_job(req, PROFILE, PREFS, ctx, j["title"], j["location"], j["work_mode"])
        d = abs(ORDER.index(m.recommendation) - ORDER.index(j["expected"]))
        band_exact += d == 0
        band_within += d <= 1
    n = len(JOBS)
    res.update(extraction_required_skill_f1=round(sum(f1s) / n, 3), extraction_experience_acc=exp_ok / n,
               extraction_work_mode_acc=mode_ok / n, band_exact_agreement=band_exact / n, band_within_one=band_within / n)

    # 4) unsupported-claim rate on first-attempt generations (strong model) for 3 labeled-strong jobs
    flagged = total = 0
    for j in [x for x in JOBS if x["expected"] == "priority"][:3]:
        missing = [s for s in j["required"] if norm_skill(s) not in {norm_skill(x) for x in PROFILE.skills}]
        ev = "\n---\n".join(c["text"] for c in rag.retrieve(j["title"] + " " + " ".join(j["required"]), k=6))
        pack = run_structured(db, "prep_materials", PREP_MATERIALS, {
            "title": j["title"], "company": "Eval Co", "required": j["required"], "responsibilities": j["responsibilities"],
            "missing": missing, "name": PROFILE.name, "skills": PROFILE.skills, "evidence": ev, "feedback": ""},
            PrepPack, strong=True)
        w = prep.validate_facts(pack, PROFILE, p.resume_text, missing)
        total += 1
        flagged += bool(w)
    res["prep_packs_with_unsupported_claims"] = f"{flagged}/{total}"

    # 5) cost / latency from ai_runs
    rows = db.execute(select(AIRun.task_type, func.count(), func.sum(AIRun.input_tokens), func.sum(AIRun.output_tokens),
                             func.avg(AIRun.latency_ms)).group_by(AIRun.task_type)).all()
    res["llm_usage"] = {t: {"calls": c, "in_tokens": i or 0, "out_tokens": o or 0, "avg_latency_ms": round(l or 0)} for t, c, i, o, l in rows}
    Path(__file__).with_name("last_run.json").write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
