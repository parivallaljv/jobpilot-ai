import logging
from datetime import datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler

from app.db import SessionLocal
from app.services import application_service as apps
from app.services import discovery, notify

log = logging.getLogger(__name__)


def _guard(fn):
    def run():
        try:
            with SessionLocal() as db:
                fn(db)
        except Exception:
            log.exception("scheduled task %s failed", fn.__name__)
    run.__name__ = fn.__name__
    return run


@_guard
def discover(db):
    log.info("discovery: %s", discovery.run_discovery(db))


@_guard
def followups(db):
    due = apps.due_followups(db)
    if due:
        notify.send("Follow-ups due: " + ", ".join(f"{d['title']} ({d['company']})" for d in due))


@_guard
def daily(db):
    notify.send(notify.daily_summary(db, datetime.utcnow() - timedelta(days=1)))


@_guard
def weekly(db):
    notify.send(notify.weekly_stats(db))


def build_scheduler() -> BackgroundScheduler:
    s = BackgroundScheduler()
    s.add_job(discover, "cron", hour="9,18", id="discover")
    s.add_job(followups, "cron", hour=9, minute=30, id="followups")
    s.add_job(daily, "cron", hour=20, id="daily")
    s.add_job(weekly, "cron", day_of_week="mon", hour=9, id="weekly")
    return s
