"""Celery worker: background ingestion + daily source recheck.
Run:  celery -A app.worker worker --loglevel=info      and      celery -A app.worker beat --loglevel=info"""
from datetime import date
from pathlib import Path
from celery import Celery
from celery.schedules import crontab
from .config import get_settings
from .db import SessionLocal

s = get_settings()
celery_app = Celery("taxai", broker=s.redis_url, backend=s.redis_url)
celery_app.conf.beat_schedule = {"recheck-official-sources": {"task": "taxai.recheck", "schedule": crontab(hour=2, minute=30)}}
celery_app.conf.timezone = "Asia/Kolkata"


@celery_app.task(name="taxai.ingest")
def ingest_task(path: str, **kw) -> dict:
    from .deps import get_store
    from .ingestion.pipeline import ingest_file
    for k in ("publication_date", "effective_from", "effective_to"):
        if kw.get(k):
            kw[k] = date.fromisoformat(kw[k])
    db = SessionLocal()
    try:
        v = ingest_file(db, get_store(), Path(path), **kw)
        return {"version_id": v.id, "sections": v.indexed_sections}
    finally:
        db.close()


@celery_app.task(name="taxai.recheck")
def recheck_task() -> dict:
    from .deps import get_store, get_retriever
    from .ingestion.recheck import recheck_sources
    db = SessionLocal()
    try:
        return recheck_sources(db, get_store())
    finally:
        db.close()
