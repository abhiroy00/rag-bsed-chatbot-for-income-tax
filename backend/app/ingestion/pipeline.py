"""Ingestion: validate -> hash/dedup -> version -> extract -> chunk -> persist -> embed.
New content is stored as PENDING and is invisible to retrieval until a human approves it."""
import hashlib
import re
import shutil
from datetime import date, datetime, timezone
from pathlib import Path
from sqlalchemy.orm import Session
from ..config import get_settings
from ..models import (Document, DocumentVersion, DocumentChunk, IngestionJob, LegalSection, LegalRule,
                      VerificationStatus)
from ..rag.chunking import chunk_pages
from ..rag.query import ACT_1961, ACT_2025
from ..rag.vectorstore import VectorStore
from .extract import extract, validate_file, ExtractionError


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def guess_act(title: str, text: str) -> str | None:
    t = (title + " " + text[:3000]).lower()
    if "income-tax act, 2025" in t or "income tax act, 2025" in t:
        return ACT_2025
    if "income-tax act, 1961" in t or "income tax act, 1961" in t:
        return ACT_1961
    return None


def ingest_file(db: Session, store: VectorStore, path: Path, *, title: str, category: str, source_name="manual upload",
                source_url: str | None = None, act_name: str | None = None, publication_date: date | None = None,
                effective_from: date | None = None, effective_to: date | None = None, tax_year: str | None = None,
                owner_id: str | None = None, org_id: str | None = None, is_private: bool = False,
                document_id: str | None = None) -> DocumentVersion:
    s = get_settings()
    job = IngestionJob(source_url=source_url, status="processing", started_at=datetime.now(timezone.utc))
    db.add(job); db.commit()
    try:
        validate_file(path, s.max_upload_mb)
        digest = sha256(path)
        dup = db.query(DocumentVersion).filter_by(content_hash=digest).first()
        if dup:
            raise ExtractionError(f"Duplicate of existing document version {dup.id}")

        doc = db.get(Document, document_id) if document_id else Document(
            title=title, category=category, source_name=source_name, source_url=source_url, owner_id=owner_id,
            org_id=org_id, is_private=is_private)
        db.add(doc); db.flush()
        n = (db.query(DocumentVersion).filter_by(document_id=doc.id).count()) + 1
        dest_dir = Path(s.upload_dir) / doc.id
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / f"v{n}_{re.sub(r'[^A-Za-z0-9._-]', '_', path.name)}"
        shutil.copyfile(path, dest)
        ver = DocumentVersion(document_id=doc.id, version=n, content_hash=digest, file_path=str(dest),
                              mime_type=path.suffix.lower(), publication_date=publication_date,
                              effective_from=effective_from, effective_to=effective_to,
                              status=VerificationStatus.PENDING, processing_status="processing")
        db.add(ver); db.flush()
        job.document_id, job.version_id = doc.id, ver.id

        pages, warnings = extract(dest)
        text_all = "\n".join(t for _, t in pages)
        if not text_all.strip():
            raise ExtractionError("No extractable text (scanned document and OCR unavailable?)")
        act = act_name or guess_act(title, text_all)
        chunks = chunk_pages(pages, category=category)

        key_to_id: dict[str, str] = {}
        rows: list[DocumentChunk] = []
        for c in chunks:
            row = DocumentChunk(
                version_id=ver.id, document_id=doc.id, text=c.text, act_name=act, chapter=c.chapter,
                section_number=c.section_number, rule_number=c.rule_number, doc_type=category, tax_year=tax_year,
                effective_from=effective_from, effective_to=effective_to, amendment_ref=c.amendment_ref,
                source_url=source_url, page_number=c.page_number, verification_status="pending",
                org_id=org_id, owner_id=owner_id if is_private else None)
            db.add(row); db.flush()
            key_to_id[c.key] = row.id
            if c.parent_key:
                row.parent_id = key_to_id[c.parent_key]
            rows.append(row)
            if c.is_parent and c.section_number:
                db.add(LegalSection(version_id=ver.id, act_name=act or "", chapter=c.chapter,
                                    section_number=c.section_number, heading=c.heading, text=c.text,
                                    page_number=c.page_number))
            elif c.is_parent and c.rule_number:
                db.add(LegalRule(version_id=ver.id, rule_set=act or title, rule_number=c.rule_number,
                                 heading=c.heading, text=c.text, page_number=c.page_number))
        children = [r for r in rows if r.parent_id]
        store.add([r.id for r in children], [r.text for r in children],
                  [{"version_id": ver.id, "document_id": doc.id, "section": r.section_number or "",
                    "doc_type": category, "page_number": r.page_number} for r in children])
        ver.indexed_sections = sum(1 for c in chunks if c.is_parent)
        ver.processing_status = "done"
        job.status = "done" if not warnings else "done_with_warnings"
        job.error = "; ".join(warnings) or None
        job.finished_at = datetime.now(timezone.utc)
        db.commit()
        return ver
    except Exception as e:
        db.rollback()
        job = db.get(IngestionJob, job.id)
        job.status, job.error, job.finished_at = "failed", str(e)[:2000], datetime.now(timezone.utc)
        db.commit()
        raise


def set_status(db: Session, version_id: str, status: VerificationStatus, user_id: str | None = None) -> DocumentVersion:
    """Human approval workflow. Approving supersedes earlier approved versions of the same document."""
    ver = db.get(DocumentVersion, version_id)
    if not ver:
        raise KeyError(version_id)
    if status == VerificationStatus.APPROVED:
        for old in db.query(DocumentVersion).filter(DocumentVersion.document_id == ver.document_id,
                                                    DocumentVersion.id != ver.id,
                                                    DocumentVersion.status == VerificationStatus.APPROVED):
            old.status = VerificationStatus.SUPERSEDED
            db.query(DocumentChunk).filter_by(version_id=old.id).update({"verification_status": "superseded"})
        ver.approved_by, ver.approved_at = user_id, datetime.now(timezone.utc)
        ver.last_verified_at = ver.approved_at
    ver.status = status
    db.query(DocumentChunk).filter_by(version_id=ver.id).update({"verification_status": status.value})
    db.commit()
    return ver
