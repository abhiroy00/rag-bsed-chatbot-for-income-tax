"""Scheduled recheck: re-download every approved official document that has a source URL. A changed file becomes a
NEW version in PENDING state - it never goes live without human approval."""
import logging
import tempfile
from pathlib import Path
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from ..models import Document, DocumentChunk, DocumentVersion, VerificationStatus
from .extract import ExtractionError
from .fetcher import FetchError, download
from .pipeline import ingest_file

log = logging.getLogger(__name__)


def recheck_sources(db: Session, store, client=None) -> dict:
    result = {"checked": 0, "new_versions": 0, "unchanged": 0, "errors": []}
    docs = db.query(Document).filter(Document.source_url.isnot(None), Document.is_private.is_(False)).all()
    for doc in docs:
        latest = (db.query(DocumentVersion).filter_by(document_id=doc.id)
                  .order_by(DocumentVersion.version.desc()).first())  # fresh query: relationship may be cached
        if not latest or latest.status != VerificationStatus.APPROVED:
            continue
        result["checked"] += 1
        try:
            with tempfile.TemporaryDirectory() as td:
                chunk = db.query(DocumentChunk).filter_by(version_id=latest.id).first()
                act = chunk.act_name if chunk else None
                f = download(doc.source_url, Path(td), client=client)
                ingest_file(db, store, f, title=doc.title, category=doc.category, source_name=doc.source_name,
                            source_url=doc.source_url, act_name=act, effective_from=latest.effective_from,
                            document_id=doc.id)
                result["new_versions"] += 1
        except ExtractionError as e:
            if "Duplicate" in str(e):
                latest.last_verified_at = datetime.now(timezone.utc)  # source re-checked and unchanged
                db.commit()
                result["unchanged"] += 1
            else:
                result["errors"].append(f"{doc.title}: {e}")
        except FetchError as e:
            result["errors"].append(f"{doc.title}: {e}")
        except Exception as e:  # keep going; one bad source must not stop the run
            log.exception("recheck failed for %s", doc.id)
            result["errors"].append(f"{doc.title}: {e}")
    return result
