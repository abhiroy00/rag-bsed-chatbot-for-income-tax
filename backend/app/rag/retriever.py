"""Hybrid retrieval: BM25 + vector, fused by RRF, metadata-filtered, reranked, then parent-expanded."""
import re
from dataclasses import dataclass
from datetime import date
from rank_bm25 import BM25Okapi
from sqlalchemy.orm import Session
from sqlalchemy import or_
from ..models import DocumentChunk
from ..config import get_settings
from .query import QueryAnalysis, ACT_1961, ACT_2025
from .vectorstore import VectorStore

_tok = re.compile(r"[a-z0-9]+")
STOP = {"the", "a", "an", "of", "to", "in", "is", "for", "and", "or", "on", "what", "how", "under", "by", "be", "are"}


def tokenize(text: str) -> list[str]:
    return [t for t in _tok.findall(text.lower()) if t not in STOP]


@dataclass
class Hit:
    chunk: DocumentChunk
    score: float            # relevance in [0,1]
    vector_sim: float = 0.0
    bm25: float = 0.0


class Retriever:
    def __init__(self, store: VectorStore, reranker=None):
        self.store = store
        self.reranker = reranker  # optional callable(query, [text]) -> [score]
        self._bm25_cache: dict[tuple, tuple[BM25Okapi, list[str]]] = {}

    def invalidate(self):
        self._bm25_cache.clear()

    # ---- candidate set: visibility + legal-metadata filters -------------------------------------------------
    def _candidates(self, db: Session, qa: QueryAnalysis, user_id: str | None, org_id: str | None) -> list[DocumentChunk]:
        q = db.query(DocumentChunk).filter(DocumentChunk.verification_status == "approved")
        # tenant isolation: global official KB, own-org docs, or own private docs
        vis = [DocumentChunk.org_id.is_(None) & DocumentChunk.owner_id.is_(None)]
        if org_id:
            vis.append(DocumentChunk.org_id == org_id)
        if user_id:
            vis.append(DocumentChunk.owner_id == user_id)
        q = q.filter(or_(*vis))
        rows = q.all()
        # Act filter: never mix the 1961 and 2025 Acts when the applicable Act is determined.
        if qa.act:
            rows = [r for r in rows if r.act_name in (qa.act, None) or r.doc_type in {"faq", "circular", "notification", "form"}]
        # effective-date filter
        ref = qa.transaction_date
        if ref:
            rows = [r for r in rows if (r.effective_from is None or r.effective_from <= ref)
                    and (r.effective_to is None or r.effective_to >= ref)]
        return rows

    def retrieve(self, db: Session, qa: QueryAnalysis, query_text: str, *, user_id=None, org_id=None) -> list[Hit]:
        s = get_settings()
        rows = self._candidates(db, qa, user_id, org_id)
        if not rows:
            return []
        by_id = {r.id: r for r in rows}
        # Use child chunks (plus unstructured chunks) for matching; parents supply context afterwards.
        match_rows = [r for r in rows if r.parent_id is not None] or rows
        corpus = [tokenize(r.text) for r in match_rows]
        bm = BM25Okapi(corpus)
        raw = bm.get_scores(tokenize(query_text))
        top_raw = max(raw) if len(raw) else 0
        bm_rank = sorted(range(len(match_rows)), key=lambda i: -raw[i])[: s.retrieval_top_k]
        bm_rank = [i for i in bm_rank if raw[i] > 0]

        allowed = {r.id for r in match_rows}
        vec = self.store.query(query_text, s.retrieval_top_k, ids=allowed)
        vec_sim = dict(vec)

        # Reciprocal rank fusion
        fused: dict[str, float] = {}
        for rank, i in enumerate(bm_rank):
            fused[match_rows[i].id] = fused.get(match_rows[i].id, 0) + 1 / (60 + rank)
        for rank, (cid, _) in enumerate(vec):
            fused[cid] = fused.get(cid, 0) + 1 / (60 + rank)

        # Exact section / rule boost: explicitly requested provisions must surface.
        for r in match_rows:
            if (r.section_number and r.section_number in qa.sections) or (r.rule_number and r.rule_number in qa.rules):
                fused[r.id] = fused.get(r.id, 0) + 0.05

        bm_by_id = {match_rows[i].id: raw[i] for i in range(len(match_rows))}
        cands = sorted(fused, key=lambda c: -fused[c])[: s.retrieval_top_k]
        hits = []
        for cid in cands:
            r = by_id[cid]
            b = bm_by_id.get(cid, 0.0)
            b_norm = b / (b + 5.0)
            v = vec_sim.get(cid, 0.0)
            exact = 1.0 if ((r.section_number in qa.sections) or (r.rule_number in qa.rules)) else 0.0
            rel = min(1.0, 0.6 * max(v, 0) + 0.4 * b_norm + 0.3 * exact)
            hits.append(Hit(r, rel, v, b))

        hits = self._rerank(query_text, hits)
        return hits

    def _rerank(self, query: str, hits: list[Hit]) -> list[Hit]:
        if not hits:
            return hits
        if self.reranker:
            scores = self.reranker(query, [h.chunk.text for h in hits])
            for h, sc in zip(hits, scores):
                h.score = max(0.0, min(1.0, sc))
        hits.sort(key=lambda h: -h.score)
        return hits

    def expand_parents(self, db: Session, hits: list[Hit], n: int) -> list[Hit]:
        """Parent-child: replace child hits by their whole section (deduplicated), keep best score."""
        out, seen = [], set()
        for h in hits:
            key = h.chunk.parent_id or h.chunk.id
            if key in seen:
                continue
            seen.add(key)
            parent = db.get(DocumentChunk, h.chunk.parent_id) if h.chunk.parent_id else h.chunk
            if parent is None or len(parent.text) > get_settings().parent_max_chars:
                parent = h.chunk   # oversized section (e.g. definitions, TDS): send only the matching passage
                seen.discard(key); seen.add(h.chunk.id)
            out.append(Hit(parent, h.score, h.vector_sim, h.bm25))
            if len(out) >= n:
                break
        return out
