"""Offline eval: deterministic scoring vs hand-labeled bands, using gold requirements (no LLM)."""
from app.ai import rag
from app.ai.matching import recommendation, score_job
from app.schemas.ai import JobRequirements
from tests.eval.data import JOBS, PREFS, PROFILE

ORDER = ["low", "normal", "recommended", "priority"]


def run():
    ctx = [c.text for c in rag.chunks_from_profile(PROFILE)]
    out = []
    for j in JOBS:
        req = JobRequirements(job_title=j["title"], required_skills=j["required"], preferred_skills=j["preferred"],
                              experience_min=j["experience_min"], location=j["location"], work_mode=j["work_mode"],
                              responsibilities=j["responsibilities"])
        m = score_job(req, PROFILE, PREFS, ctx, j["title"], j["location"], j["work_mode"])
        out.append((j, m))
    return out


def test_dataset_size():
    assert len(JOBS) == 20


def test_band_agreement_and_ranking():
    res = run()
    exact = sum(m.recommendation == j["expected"] for j, m in res) / len(res)
    within_one = sum(abs(ORDER.index(m.recommendation) - ORDER.index(j["expected"])) <= 1 for j, m in res) / len(res)
    print(f"\nband exact agreement={exact:.0%} within-one-band={within_one:.0%}")
    for j, m in res:
        print(f"{m.score:5.1f} {m.recommendation:11s} expected={j['expected']:11s} {j['title']} / {j['location']}")
    assert within_one == 1.0  # never more than one band off
    assert exact >= 0.75
    # ranking sanity: every labeled-priority job outranks every labeled-low job
    assert min(m.score for j, m in res if j["expected"] == "priority") > max(m.score for j, m in res if j["expected"] == "low")
