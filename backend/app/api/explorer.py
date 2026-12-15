"""Act explorer, notifications feed, old-vs-new comparison."""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from ..db import get_db
from ..models import (Document, DocumentVersion, LegalSection, Role, SectionMapping, User, VerificationStatus)
from ..rag.query import ACT_1961, ACT_2025
from ..security import audit, current_user, rate_limit, require_roles

router = APIRouter(prefix="/api", tags=["explorer"], dependencies=[Depends(rate_limit)])
staff = require_roles(Role.ADMIN)


def _approved_sections(db: Session, act: str):
    return (db.query(LegalSection).join(DocumentVersion, LegalSection.version_id == DocumentVersion.id)
            .join(Document, DocumentVersion.document_id == Document.id)
            .filter(DocumentVersion.status == VerificationStatus.APPROVED, LegalSection.act_name == act,
                    Document.is_private.is_(False)))


def _num_key(n: str):
    import re
    m = re.match(r"(\d+)([A-Z]*)", n)
    return (int(m.group(1)), m.group(2)) if m else (10 ** 6, n)


@router.get("/acts")
def acts(user: User = Depends(current_user), db: Session = Depends(get_db)):
    out = []
    for act in (ACT_2025, ACT_1961):
        n = _approved_sections(db, act).count()
        out.append({"act": act, "sections": n})
    return out


@router.get("/acts/tree")
def tree(act: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Chapters -> sections (headings only; text is fetched per section)."""
    rows = sorted(_approved_sections(db, act).all(), key=lambda s: _num_key(s.section_number))
    chapters: dict[str, list] = {}
    for s in rows:
        chapters.setdefault(s.chapter or "(no chapter)", []).append(
            {"section": s.section_number, "heading": s.heading, "page": s.page_number})
    return [{"chapter": c, "sections": v} for c, v in chapters.items()]


@router.get("/acts/section")
def section(act: str, number: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = _approved_sections(db, act).filter(LegalSection.section_number == number.upper()).first()
    if not s:
        raise HTTPException(404, "Section not found in approved documents")
    doc = db.get(DocumentVersion, s.version_id).document
    return {"act": s.act_name, "chapter": s.chapter, "section": s.section_number, "heading": s.heading,
            "text": s.text, "page": s.page_number, "title": doc.title, "source_url": doc.source_url}


@router.get("/notifications")
def notifications(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Latest approved notifications/circulars/finance-act documents, newest first."""
    q = (db.query(DocumentVersion).join(Document).filter(
        Document.category.in_(["notification", "circular", "finance_act", "faq"]),
        Document.is_private.is_(False), DocumentVersion.status == VerificationStatus.APPROVED)
        .order_by(DocumentVersion.publication_date.desc().nullslast(), DocumentVersion.created_at.desc()).limit(100))
    return [{"title": v.document.title, "category": v.document.category, "published": v.publication_date,
             "effective_from": v.effective_from, "source_url": v.document.source_url,
             "verified_at": v.last_verified_at, "document_id": v.document_id} for v in q]


class MappingIn(BaseModel):
    old_section: str = Field(min_length=1, max_length=30)
    new_section: str = Field(min_length=1, max_length=30)
    note: str = Field(default="", max_length=2000)
    source_reference: str = Field(default="", max_length=1000)
    verified: bool = False


@router.post("/mappings", status_code=201)
def add_mapping(body: MappingIn, request: Request, user: User = Depends(staff), db: Session = Depends(get_db)):
    if body.verified and not body.source_reference:
        raise HTTPException(422, "A verified mapping needs a source reference")
    m = SectionMapping(old_section=body.old_section.upper(), new_section=body.new_section.upper(), note=body.note,
                       source_reference=body.source_reference, verified=body.verified, created_by=user.id)
    db.add(m)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(409, "Mapping already exists")
    audit(db, user, "mapping_add", m.id, request=request)
    return {"id": m.id}


@router.get("/compare")
def compare(old: str | None = None, new: str | None = None, user: User = Depends(current_user),
            db: Session = Depends(get_db)):
    """Side-by-side of a 1961-Act section and a 2025-Act section. Pairing is explicit (user-supplied or from a
    stored mapping) - never inferred from equal numbers."""
    if not old and not new:
        raise HTTPException(422, "Provide old and/or new section number")
    mapping = None
    if old and not new:
        mapping = db.query(SectionMapping).filter_by(old_section=old.upper()).order_by(SectionMapping.verified.desc()).first()
        new = mapping.new_section if mapping else None
    elif new and not old:
        mapping = db.query(SectionMapping).filter_by(new_section=new.upper()).order_by(SectionMapping.verified.desc()).first()
        old = mapping.old_section if mapping else None
    elif old and new:
        mapping = db.query(SectionMapping).filter_by(old_section=old.upper(), new_section=new.upper()).first()

    def get(act, n):
        if not n:
            return None
        s = _approved_sections(db, act).filter(LegalSection.section_number == n.upper()).first()
        return {"section": s.section_number, "heading": s.heading, "text": s.text, "page": s.page_number,
                "chapter": s.chapter} if s else {"section": n.upper(), "missing": True}
    return {"old": get(ACT_1961, old), "new": get(ACT_2025, new),
            "mapping": {"verified": mapping.verified, "note": mapping.note, "source": mapping.source_reference} if mapping else None,
            "warning": None if (mapping and mapping.verified) else
            "No verified mapping between these provisions. Section numbers do not correspond automatically between the two Acts; compare the text and confirm with official sources."}
