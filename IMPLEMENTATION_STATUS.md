# Implementation status (updated 2026-12-15)

Legend: ✅ done & tested · 🟡 partial · ⬜ not started

| Area | Status | Notes |
|---|---|---|
| Architecture doc | ✅ | PROJECT_ARCHITECTURE.md |
| DB models (19 listed + section_mappings) + Alembic initial migration | ✅ | Migration applies cleanly on SQLite; **not yet run against PostgreSQL** |
| Auth (JWT, bcrypt), RBAC, audit log, rate limiting | ✅ | In-memory limiter (single process); first registered user = super admin |
| APIsFreeLLM provider (retry, timeout, 429, streaming) | ✅ | Live calls verified (chat + stream, and via the running app). Provider reports no token usage |
| Query analysis, tax-year/Act determination, clarification | ✅ | Rule-based; English/Hinglish/Hindi detection |
| Section-aware chunking, parent-child, amendment refs | 🟡 | Hardened for footnotes/restarted numbering; tested on synthetic text and a generated multi-page PDF. **Real Act PDF not yet ingested** – use `python scripts_ingest.py audit <pdf>` |
| Ingestion: upload, hash dedup, versions, approval, supersede, job log | ✅ | |
| Ingestion: official-source fetcher + scheduled recheck | ✅ | Allow-list, robots.txt, unit-tested with a mock transport. Changed content → new *pending* version; unchanged → "last verified" refreshed |
| Celery worker (`app/worker.py`) | 🟡 | Ingest + daily recheck tasks written; **never run against a real Redis**. Upload endpoint is still synchronous |
| OCR | 🟡 | Uses pytesseract if installed (Dockerfile installs it); otherwise pages flagged in job warnings |
| Hybrid retrieval + rerank + threshold | 🟡 | Heuristic rerank only (cross-encoder hook exists). BM25 rebuilt per query – needs caching for large KBs |
| Citation validation | ✅ | |
| Tax engine (deterministic, Decimal) | ✅ | Tested with a **synthetic** config. **No real 2026-27 config exists** – enter via Settings, super admin verifies |
| Tax: HRA/exemption calc, TDS tables, detailed set-off rules | ⬜ | Only generic slab/rebate/surcharge/cess/capital-gain-rate/deduction-limit logic |
| REST API (chat, stream, docs, sections, explorer, compare, notifications, tax, admin) | ✅ | 75 tests pass |
| Old-vs-New comparison + mapping table | ✅ | Admin-maintained with verified flag and warnings; **no mappings pre-loaded** (must come from official sources) |
| Evaluation harness (`backend/eval`) | 🟡 | Precision/recall/MRR, citation correctness, unsupported-claim rate, refusal accuracy – tested. **`dataset.jsonl` is empty**: items must be verified against the real Act, so none were invented |
| React frontend (14 screens) | ✅ | Driven end-to-end in headless Chromium: login, streamed chat with citation panel, every page, no console errors except the expected calculator 409. Not tested on mobile widths or non-Chromium browsers |
| Docker / Compose | 🟡 | Written (api, postgres, redis, web, worker profile); **never built or run** – `docker` is not on PATH in the tool shell |
| Docs: user guide, security, verification workflow, deployment | ✅ | `docs/`; OpenAPI at `/docs` when running |

## Test results
`cd backend && .venv\Scripts\python -m pytest` → 75 passed. Tests use a hashing embedder and fake LLM
(plus synthetic legal text), so they say nothing about real legal accuracy. Real-embedder and live-LLM runs were
done separately as smoke tests with synthetic documents.

## Real Income-tax Act 2025 PDF
Not ingested. incometaxindia.gov.in returns *Access Denied* and incometax.gov.in serves a bot-check page to automated
clients; the spec forbids bypassing access controls. Download the PDF manually in a browser, then:
```
cd backend
.venv\Scripts\python scripts_ingest.py audit  "Income-tax-Act-2025.pdf" --category act
.venv\Scripts\python scripts_ingest.py ingest "Income-tax-Act-2025.pdf" --title "Income-tax Act, 2025" --category act --act "Income-tax Act, 2025" --source-url https://www.incometaxindia.gov.in/en/income-tax-act-202511 --effective-from 2026-04-01
```
then review it in the Document Library and approve.
