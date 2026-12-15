# Architecture – Income Tax AI Research Assistant (India)

## Request flow
```
Question → analyze (language, category, tax year, Act, sections)   app/rag/query.py   [deterministic]
        → needs year? → ask clarification (no LLM call)
        → hybrid retrieval: BM25 + Chroma vectors → RRF fusion      app/rag/retriever.py
        → filters: approved only · tenant/private visibility · Act (1961 vs 2025) · effective date
        → exact section/rule boost → rerank → parent-section expansion
        → relevance threshold → below it: fixed "could not verify" reply (no LLM call)
        → grounded prompt (sources = untrusted data) → APIsFreeLLM  app/llm/
        → citation validation (fake [Sn], unknown section numbers stripped/flagged)  app/rag/citations.py
```

## Key decisions
| Topic | Decision | Why |
|---|---|---|
| Which Act applies | Pure code: assessment year / date < 1 Apr 2026 → 1961 Act; tax year ≥ 2026-27 → 2025 Act; unknown → ask | Legal applicability must not be an LLM guess; Acts are never mixed in retrieval |
| Roles | Enum on `users` (super_admin, admin, ca, user) instead of a `roles` table | Fixed set; fewer joins. Role is re-read from DB on every request, never trusted from the JWT |
| Embeddings | Local sentence-transformers (all-MiniLM-L6-v2) behind `EmbeddingProvider` | APIsFreeLLM documents no embeddings endpoint |
| LLM | `LLMProvider` interface + APIsFreeLLM (chat + SSE streaming only). Failure → HTTP 503, **never** another model | Spec requirement. Validated live: base `https://api.apisfreellm.com/v1`, model `free-ai`, 32k ctx, 10k req/day/IP, no key |
| Approval workflow | New/uploaded official docs are `pending` and invisible to retrieval until an admin approves; approving supersedes the previous version | Human gate before legal updates go live |
| Tax numbers | No slabs shipped. Engine reads a per-tax-year config that must be `verified` with a `source_reference`; otherwise calculator refuses (HTTP 409) | Cannot verify 2026-27 rates offline; hardcoding them would violate the spec |
| Tenancy | Chunks carry `org_id`/`owner_id`; private uploads visible only to owner | Data isolation |
| Privacy | APIsFreeLLM logs IP/UA/request metadata and is a public service | Do not send other people's personal data/confidential documents in prompts |

## Layout
`backend/app/{llm,rag,ingestion,tax,api}`, `backend/tests`, `backend/alembic`, `deploy/nginx.conf`, `docker-compose.yml`.
