import tempfile
from datetime import date
from pathlib import Path
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from ..config import get_settings
from ..db import get_db
from ..deps import get_retriever, get_store
from ..ingestion.extract import ExtractionError
from ..ingestion.pipeline import ingest_file, set_status
from ..models import Document, DocumentChunk, DocumentVersion, IngestionJob, LegalSection, Role, User, VerificationStatus
from ..security import audit, current_user, rate_limit, require_roles

router = APIRouter(prefix="/api", tags=["documents"], dependencies=[Depends(rate_limit)])
CATEGORIES = {"act", "rules", "finance_act", "notification", "circular", "faq", "form", "guidance", "other"}
staff = require_roles(Role.ADMIN)


def _visible(doc: Document, user: User) -> bool:
    if user.role in (Role.SUPER_ADMIN, Role.ADMIN):
        return True
    if doc.is_private:
        return doc.owner_id == user.id
    return doc.org_id is None or doc.org_id == user.org_id


@router.post("/documents/upload", status_code=201)
async def upload(request: Request, file: UploadFile = File(...), title: str = Form(..., max_length=500),
                 category: str = Form(...), source_name: str = Form("manual upload"),
                 source_url: str | None = Form(None), act_name: str | None = Form(None),
                 publication_date: date | None = Form(None), effective_from: date | None = Form(None),
                 effective_to: date | None = Form(None), tax_year: str | None = Form(None),
                 private: bool = Form(False), user: User = Depends(current_user), db: Session = Depends(get_db),
                 store=Depends(get_store), retriever=Depends(get_retriever)):
    if category not in CATEGORIES:
        raise HTTPException(422, f"category must be one of {sorted(CATEGORIES)}")
    # Only staff may add to the shared official KB; everyone else uploads private documents.
    is_staff = user.role in (Role.ADMIN, Role.SUPER_ADMIN)
    if not is_staff and not private:
        raise HTTPException(403, "Only administrators can add documents to the shared knowledge base")
    s = get_settings()
    data = await file.read(s.max_upload_mb * 1024 * 1024 + 1)
    if len(data) > s.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, "File too large")
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / Path(file.filename or "upload").name  # strip any client-supplied path
        p.write_bytes(data)
        try:
            ver = ingest_file(db, store, p, title=title, category=category, source_name=source_name,
                              source_url=source_url, act_name=act_name, publication_date=publication_date,
                              effective_from=effective_from, effective_to=effective_to, tax_year=tax_year,
                              owner_id=user.id, org_id=user.org_id if not private or is_staff else user.org_id,
                              is_private=private)
        except ExtractionError as e:
            raise HTTPException(422, str(e))
    if private:  # user's own private documents need no legal review to be usable by their owner
        set_status(db, ver.id, VerificationStatus.APPROVED, user.id)
    retriever.invalidate()
    audit(db, user, "document_upload", ver.id, {"title": title, "private": private}, request)
    return {"version_id": ver.id, "document_id": ver.document_id, "status": ver.status.value,
            "indexed_sections": ver.indexed_sections}


@router.get("/documents")
def list_documents(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Document verification dashboard data."""
    out = []
    for v in db.query(DocumentVersion).order_by(DocumentVersion.created_at.desc()).all():
        d = v.document
        if not _visible(d, user):
            continue
        out.append({"version_id": v.id, "document_id": d.id, "title": d.title, "category": d.category,
                    "source": d.source_name, "source_url": d.source_url, "publication_date": v.publication_date,
                    "effective_date": v.effective_from, "last_verified": v.last_verified_at, "version": v.version,
                    "processing_status": v.processing_status, "indexed_sections": v.indexed_sections,
                    "verification_status": v.status.value, "private": d.is_private})
    return out


@router.post("/documents/versions/{vid}/{action}")
def review(vid: str, action: str, request: Request, user: User = Depends(staff), db: Session = Depends(get_db),
           retriever=Depends(get_retriever)):
    mapping = {"approve": VerificationStatus.APPROVED, "reject": VerificationStatus.REJECTED}
    if action not in mapping:
        raise HTTPException(404, "Unknown action")
    try:
        v = set_status(db, vid, mapping[action], user.id)
    except KeyError:
        raise HTTPException(404, "Version not found")
    retriever.invalidate()
    audit(db, user, f"document_{action}", vid, request=request)
    return {"version_id": v.id, "status": v.status.value}


@router.get("/chunks/{chunk_id}")
def chunk(chunk_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Citation click-through: returns the cited text, page and source."""
    c = db.get(DocumentChunk, chunk_id)
    doc = db.get(Document, c.document_id) if c else None
    if not c or not _visible(doc, user):
        raise HTTPException(404, "Not found")
    return {"id": c.id, "text": c.text, "section": c.section_number, "rule": c.rule_number, "page": c.page_number,
            "act": c.act_name, "chapter": c.chapter, "document_id": doc.id, "title": doc.title,
            "source_url": c.source_url or doc.source_url, "status": c.verification_status}


@router.get("/documents/{doc_id}/file")
def download(doc_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    doc = db.get(Document, doc_id)
    if not doc or not _visible(doc, user) or not doc.versions:
        raise HTTPException(404, "Not found")
    return FileResponse(doc.versions[-1].file_path)


@router.get("/sections/search")
def section_search(q: str = "", act: str | None = None, number: str | None = None,
                   user: User = Depends(current_user), db: Session = Depends(get_db)):
    query = (db.query(LegalSection).join(DocumentVersion, LegalSection.version_id == DocumentVersion.id)
             .filter(DocumentVersion.status == VerificationStatus.APPROVED))
    if act:
        query = query.filter(LegalSection.act_name == act)
    if number:
        query = query.filter(LegalSection.section_number == number.upper())
    if q:
        like = f"%{q[:100]}%"
        query = query.filter(LegalSection.heading.ilike(like) | LegalSection.text.ilike(like))
    return [{"act": s.act_name, "chapter": s.chapter, "section": s.section_number, "heading": s.heading,
             "page": s.page_number, "text": s.text[:1500]} for s in query.limit(50)]


@router.get("/ingestion/jobs")
def jobs(user: User = Depends(staff), db: Session = Depends(get_db)):
    return [{"id": j.id, "status": j.status, "error": j.error, "source_url": j.source_url, "created_at": j.created_at}
            for j in db.query(IngestionJob).order_by(IngestionJob.created_at.desc()).limit(100)]
