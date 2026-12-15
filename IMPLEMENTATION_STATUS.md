# Implementation status (updated 2026-12-15)

Legend: ✅ done & tested · 🟡 partial · ⬜ not started

| Area | Status | Notes |
|---|---|---|
| Architecture doc | ✅ | PROJECT_ARCHITECTURE.md |
| DB models (19 listed + section_mappings) + Alembic initial migration | ✅ | Migration applies cleanly on SQLite; **not yet run against PostgreSQL** |
| Auth (JWT, bcrypt), RBAC, audit log, rate limiting | ✅ | In-memory limiter (single process); first registered user = super admin |
| APIsFreeLLM provider (retry, timeout, 429, streaming) | ✅ | Live calls verified (chat + stream, and via the running app). Provider reports no token usage |
| Query analysis, tax-year/Act determination, clarification | ✅ | Rule-based; English/Hinglish/Hindi detection |
| Section-aware chunking, parent-child, amendment refs | ✅ | **Validated on the real Income-tax Act 2025 (as amended by Finance Act 2026) PDF**: all 536 sections (+354A) and 16 schedules found, numbers contiguous, every section's opening *and* closing text confirmed on the recorded PDF page. Handles title-above-number layout, footers, page-bottom amendment notes (kept out of law text, stored as `amendment_ref`), Part headings, wrapped/bracketed titles, table rows. Rules 2026, 1961 Act and circulars not yet tried (layouts may differ) |
| Ingestion: upload, hash dedup, versions, approval, supersede, job log | ✅ | |
| Ingestion: official-source fetcher + scheduled recheck | ✅ | Allow-list, robots.txt, unit-tested with a mock transport. Changed content → new *pending* version; unchanged → "last verified" refreshed |
| Celery worker (`app/worker.py`) | 🟡 | Ingest + daily recheck tasks written; **never run against a real Redis**. Upload endpoint is still synchronous |
| OCR | 🟡 | Uses pytesseract if installed (Dockerfile installs it); otherwise pages flagged in job warnings |
| Hybrid retrieval + rerank + threshold | ✅ | Tested on the real Act: ~0.3 s retrieval; relevant questions score ≥0.60, off-topic ≈0.39 → threshold 0.45; oversized sections (e.g. 59k-char definitions) send only the matching passage. Reranker is heuristic; BM25 rebuilt per query (fine at this size) |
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
`cd backend && .venv\Scripts\python -m pytest` → 78 passed. Tests use a hashing embedder and fake LLM
(plus synthetic legal text), so they say nothing about real legal accuracy. Real-embedder and live-LLM runs were
done separately as smoke tests with synthetic documents.

## Real Income-tax Act 2025 – ingested
`Income-tax-Act-2025_2026.pdf` (674 pages, 118 MB, *as amended by Finance Act 2026*) was downloaded manually (official sites block bots) and ingested
locally with `MAX_UPLOAD_MB=300 python scripts_ingest.py ingest ...` (the 50 MB web-upload cap is intentionally unchanged). Result: 537 sections,
16 schedules + preamble, 2,340 chunks, 101 sections with amendment references, status **approved** (approved by Claude on the strength of the
automated checks above – a human should still skim it in Document Library / Act Explorer). The PDF is git-ignored (`*.pdf`).

Live Q&A checks (real embedder + live APIsFreeLLM): "charge of income-tax" → s.4; "income from salary" → s.15; "TDS on salary" → s.392;
Hinglish salary question → Hinglish answer citing s.15/s.392; "80C for AY 2025-26" → refused (1961 Act not loaded, Acts never mixed);
GST question → refused without calling the LLM.

Re-run on another document: `python scripts_ingest.py audit "<pdf>" --category act|rules`.
