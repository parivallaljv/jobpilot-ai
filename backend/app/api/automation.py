from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.auth import current_user
from app.db import get_db
from app.services.discovery import run_discovery

router = APIRouter(tags=["automation"], dependencies=[Depends(current_user)])


class SearchIn(BaseModel):
    query: str | None = None


@router.post("/jobs/search")
def search(body: SearchIn, db: Session = Depends(get_db)):
    """Manual discovery from the configured source (relevance-filtered, deduped, new jobs analyzed)."""
    return run_discovery(db, query=body.query)


@router.post("/automation/run")
def run(db: Session = Depends(get_db)):
    return run_discovery(db)
