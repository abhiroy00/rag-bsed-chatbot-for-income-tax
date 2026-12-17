import json
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from ..db import get_db
from ..deps import get_engine
from ..llm.base import ChatMessage, LLMError
from ..models import Citation, Conversation, Document, DocumentChunk, Message, UsageRecord, User, UserFeedback
from ..rag.engine import RagEngine
from ..security import current_user, rate_limit

router = APIRouter(prefix="/api", tags=["chat"], dependencies=[Depends(rate_limit)])
DAILY_LIMIT = 200


class ChatIn(BaseModel):
    question: str = Field(min_length=2, max_length=4000)
    conversation_id: str | None = None
    tax_year: str | None = Field(default=None, pattern=r"^20\d{2}-\d{2}$")


def _conv(db: Session, user: User, body: ChatIn) -> Conversation:
    if body.conversation_id:
        c = db.get(Conversation, body.conversation_id)
        if not c or c.user_id != user.id:  # user data isolation
            raise HTTPException(404, "Conversation not found")
        return c
    return Conversation(user_id=user.id, title=body.question[:80], tax_year=body.tax_year)


def _history(c: Conversation) -> list[ChatMessage]:
    return [ChatMessage(m.role, m.content) for m in c.messages[-6:]]


def _check_quota(db: Session, user: User):
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    n = db.query(UsageRecord).filter(UsageRecord.user_id == user.id, UsageRecord.kind == "chat",
                                     UsageRecord.created_at >= today).count()
    if n >= DAILY_LIMIT:
        raise HTTPException(429, "Daily question limit reached")


def _persist(db, user, conv, question, answer, sources, status, meta) -> Message:
    if conv.id is None:
        db.add(conv)
        db.flush()
    db.add(Message(conversation_id=conv.id, role="user", content=question))
    m = Message(conversation_id=conv.id, role="assistant", content=answer, meta={**meta, "status": status})
    db.add(m); db.flush()
    for s in sources:
        db.add(Citation(message_id=m.id, chunk_id=s["chunk_id"], marker=s["marker"], score=s["score"]))
    db.add(UsageRecord(user_id=user.id, kind="chat", tokens=meta.get("tokens", 0)))
    db.commit()
    return m


@router.post("/chat")
def chat(body: ChatIn, user: User = Depends(current_user), db: Session = Depends(get_db),
         engine: RagEngine = Depends(get_engine)):
    _check_quota(db, user)
    conv = _conv(db, user, body)
    try:
        r = engine.answer(db, body.question, _history(conv), tax_year=body.tax_year or conv.tax_year,
                          user_id=user.id, org_id=user.org_id)
    except LLMError as e:  # never fall back to another model
        raise HTTPException(503, f"The AI provider (APIsFreeLLM) is unavailable: {e}")
    a = r.analysis
    meta = {"act": a.act, "tax_year": a.tax_year, "category": a.category, "language": a.language,
            "confidence": r.confidence, "citation_report": r.citation_report,
            "tokens": sum(r.usage.values()) if r.usage else 0}
    m = _persist(db, user, conv, body.question, r.answer, r.sources, r.status, meta)
    return {"conversation_id": conv.id, "message_id": m.id, "answer": r.answer, "status": r.status,
            "sources": r.sources, "confidence": r.confidence, "analysis": meta}


@router.post("/chat/stream")
def chat_stream(body: ChatIn, user: User = Depends(current_user), db: Session = Depends(get_db),
                engine: RagEngine = Depends(get_engine)):
    _check_quota(db, user)
    conv = _conv(db, user, body)
    history = _history(conv)

    def gen():
        final = None
        try:
            for ev in engine.answer_stream(db, body.question, history, tax_year=body.tax_year or conv.tax_year,
                                           user_id=user.id, org_id=user.org_id):
                if ev["type"] == "final":
                    final = ev
                    m = _persist(db, user, conv, body.question, ev["answer"], ev["sources"], ev["status"],
                                 {"confidence": ev["confidence"], "citation_report": ev.get("citation_report", {})})
                    ev = {**ev, "conversation_id": conv.id, "message_id": m.id}
                yield f"data: {json.dumps(ev, default=str)}\n\n"
        except LLMError as e:
            yield f"data: {json.dumps({'type': 'error', 'message': f'AI provider unavailable: {e}'})}\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream")


@router.get("/conversations")
def conversations(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.query(Conversation).filter_by(user_id=user.id).order_by(Conversation.created_at.desc()).limit(100).all()
    return [{"id": c.id, "title": c.title, "tax_year": c.tax_year, "created_at": c.created_at} for c in rows]


@router.get("/conversations/{cid}")
def conversation(cid: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    c = db.get(Conversation, cid)
    if not c or c.user_id != user.id:
        raise HTTPException(404, "Conversation not found")
    def cite(x: Citation) -> dict:
        ch = db.get(DocumentChunk, x.chunk_id)
        doc = db.get(Document, ch.document_id) if ch else None
        label = (f"Section {ch.section_number}" if ch and ch.section_number else
                 f"Rule {ch.rule_number}" if ch and ch.rule_number else (ch.doc_type if ch else ""))
        return {"marker": x.marker, "chunk_id": x.chunk_id, "score": x.score, "label": label,
                "title": doc.title if doc else "", "act_name": ch.act_name if ch else None,
                "page": ch.page_number if ch else None}
    return {"id": c.id, "title": c.title, "messages": [
        {"id": m.id, "role": m.role, "content": m.content, "meta": m.meta,
         "citations": [cite(x) for x in m.citations]} for m in c.messages]}


class FeedbackIn(BaseModel):
    rating: int = Field(ge=-1, le=1)
    comment: str = Field(default="", max_length=2000)


@router.post("/messages/{mid}/feedback", status_code=201)
def feedback(mid: str, body: FeedbackIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    m = db.get(Message, mid)
    if not m or m.conversation.user_id != user.id:
        raise HTTPException(404, "Message not found")
    db.add(UserFeedback(message_id=mid, user_id=user.id, rating=body.rating, comment=body.comment)); db.commit()
    return {"ok": True}
