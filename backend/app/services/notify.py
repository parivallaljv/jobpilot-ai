import logging

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Job
from app.services import application_service as apps

log = logging.getLogger(__name__)


def send(text: str) -> bool:
    """Telegram message. No-op (False) when not configured; never raises."""
    if not (settings.telegram_bot_token and settings.telegram_chat_id):
        return False
    try:
        r = httpx.post(f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage",
                       json={"chat_id": settings.telegram_chat_id, "text": text[:4000]}, timeout=10)
        return r.is_success
    except httpx.HTTPError:
        log.exception("telegram send failed")
        return False


def priority_alert(job: Job) -> bool:
    return send(f"High match {job.match_score:.0f}%: {job.title} at {job.company}\n{job.source_url}")


def daily_summary(db: Session, new_since) -> str:
    from sqlalchemy import select

    top = db.scalars(select(Job).where(Job.discovered_at >= new_since, Job.match_score.is_not(None))
                     .order_by(Job.match_score.desc()).limit(5)).all()
    lines = [f"JobPilot daily summary: {len(top)} analyzed new job(s)"]
    lines += [f"- {j.match_score:.0f}% {j.title} at {j.company}" for j in top]
    due = apps.due_followups(db)
    if due:
        lines.append(f"Follow-ups due: {', '.join(d['company'] for d in due)}")
    return "\n".join(lines)


def weekly_stats(db: Session) -> str:
    s = apps.stats(db)
    return (f"JobPilot weekly: {s['jobs_total']} jobs, applied {s['applied_total']}, response rate "
            f"{s['response_rate_pct']}%, interview rate {s['interview_rate_pct']}%, offers {s['offers']}. "
            f"Top missing skills: {', '.join(k for k, _ in s['top_missing_skills']) or '-'}")
