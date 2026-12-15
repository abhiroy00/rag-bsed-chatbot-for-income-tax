# ai.md – Handoff notes (work done with Claude Code, as of 2026-12-15)

Project: **Income Tax AI Research Assistant – India** (RAG chatbot). Spec: `read.md`.
Read this first, then `IMPLEMENTATION_STATUS.md` (status table) and `PROJECT_ARCHITECTURE.md` (design).

## 1. What exists now

| Layer | Where | State |
|---|---|---|
| Backend (FastAPI, SQLAlchemy, Alembic) | `backend/app` | Working. **78 tests pass** |
| RAG engine | `backend/app/rag` | **Working on the real Income-tax Act 2025** (live LLM, real embedder) |
| LLM provider (APIsFreeLLM) | `backend/app/llm` | Verified live (chat + streaming) |
| Ingestion + approval workflow + scheduled recheck | `backend/app/ingestion`, `backend/scripts_ingest.py` | Working; **real Act ingested (537 sections, approved)**; recheck tested with mocks only |
| Tax calculator | `backend/app/tax` | Engine tested; **no real tax-year config loaded** |
| Celery worker | `backend/app/worker.py` | Written, never run against Redis |
| Eval harness | `backend/eval` | Written + tested; **dataset is empty** |
| Frontend (React+Vite+TS+Tailwind) | `frontend/` | 14 screens; driven end-to-end in headless Chromium |
| Docker / compose | `docker-compose.yml`, `*/Dockerfile`, `frontend/nginx.conf` | Written; `compose config` validates; **image build never completed** |
| Docs | `docs/`, `PROJECT_ARCHITECTURE.md`, `IMPLEMENTATION_STATUS.md`, `TODO.md`, `REPORT.md` | |

## 2. Run it locally (no Docker)
```powershell
# one-time
cd backend; uv venv --python 3.12 .venv; uv pip install --python .venv\Scripts\python.exe -r requirements.txt
cd ..\frontend; npm install
# every time
.\start-local.ps1        # API http://localhost:8000 (/docs = OpenAPI), UI http://localhost:5173
```
* Python **3.12** is required (3.14 lacks wheels for the ML stack). SQLite is the local DB; Postgres is for Docker/production.
* The **first registered account becomes super admin**.
* Tests: `cd backend; .venv\Scripts\python -m pytest`. Tests use a fake LLM, a hashing embedder and *synthetic* legal text – they prove plumbing, not legal accuracy.
* First request downloads `all-MiniLM-L6-v2` (~90 MB) from Hugging Face.

## 3. How a question is answered (`backend/app/rag`)
1. `query.py` – deterministic analysis: language (en/hi/hinglish), category, tax year, assessment year, transaction date, sections/rules. **Which Act applies is decided in code, not by the LLM**: AY or date < 1‑Apr‑2026 → 1961 Act; tax year ≥ 2026‑27 → 2025 Act; unknown + year‑sensitive topic → ask a clarification (no LLM call).
2. `retriever.py` – candidates = *approved* chunks only, visible to the user (shared KB / own org / own private), filtered by Act and effective date → BM25 + Chroma vectors → RRF → exact section boost → rerank (heuristic) → parent‑section expansion.
3. `engine.py` – below relevance threshold → fixed "could not verify" reply, **no LLM call**; weak sources (< 50 % of top score) dropped; grounded prompt (`prompts.py`) where sources are untrusted data.
4. `citations.py` – strips invented `[Sn]`, flags section numbers not present in the sources.
5. LLM failure → HTTP 503. **There is deliberately no fallback model.**

## 4. Key decisions (and why)
* **No tax slabs/rates are shipped.** Could not verify 2026‑27 numbers from official sources; the spec forbids unverified hardcoding. Calculator returns 409 until an admin enters a config (Settings screen / `backend/app/tax/configs/TEMPLATE.json`) with an official source reference and a **super admin verifies** it.
* **Human approval gate.** Uploaded/recheck-discovered documents are `pending` and invisible everywhere until an admin approves; approving supersedes the previous version.
* **Old↔new section mapping is admin-maintained** (`section_mappings`); equal numbers are never assumed to correspond. Nothing is pre-loaded.
* **Embeddings are local** (APIsFreeLLM documents no embeddings endpoint). Roles are an enum column, not a table.
* **APIsFreeLLM facts** (checked on its site 2026‑12): base `https://api.apisfreellm.com/v1`, model `free-ai`, OpenAI‑compatible chat only, 32k context, 10k req/day per IP, no key needed, **logs request metadata → never send other people's personal data/confidential documents**.
* Official sites **block bots** (incometaxindia.gov.in → "Access Denied", incometax.gov.in → bot check). We do **not** bypass this (spec). The Act PDF must be downloaded manually in a browser.

## 5. Bugs found by testing and fixed (so nobody re-introduces them)
* Chat page wiped source chips after the answer (navigation re-fetched the conversation). Now skipped for conversations created in-page; history API returns full citation details.
* Recheck missed a just-created version (cached SQLAlchemy relationship) → uses a fresh query.
* Chunker mistook footnotes ("1. Subs. by Act…") and restarted numbering for sections → heading guard + ascending-number rule.
* Weak sources were passed to the LLM → relative-score filter.
* Cold first request was slow → embedder warmed at startup.

## 6. Real Act ingestion (done 2026-12-15) – what we learned about the PDF
* File: official "Income-tax Act, 2025 **as amended by Finance Act, 2026**", 674 pp, 118 MB, good text layer (no OCR needed). Not committed (`*.pdf` ignored).
* Layout quirks the chunker (`backend/app/rag/chunking.py`) now handles: section **title is the line above** the number line; every page ends with a
  *Income Tax Department … Downloaded/Printed … Page x of y* footer; amendment **footnotes at page bottom** quote old text ("Prior to its substitution…") – kept out of the legal text, stored as `amendment_ref`;
  U+FFFD junk after clause numbers; `94 .` (space before dot); titles wrapped on two lines / bracketed `[Title.` / missing final period; bare `169.` number lines;
  Part headings (`B.—Salaries`, `3. —Executors`); table rows with bare numbers inside definitions; `[***]` omitted sections; `[SCHEDULE I`.
* Style (title-above vs inline) is auto-detected per document; section numbers must ascend (≤ +15 jump) so footnotes/schedule rows can't become sections.
* Verification method (repeat for each new document): `audit` CLI → check missing integers/duplicates → compare each section's first and last 50 chars with the PDF page text. Result: 537/537 OK.
* Section 2 (definitions) is 59k chars and s.393 (TDS table) 41k chars: parents over `PARENT_MAX_CHARS` (6000) are not expanded; only the matching passage is sent to the LLM.
* Retrieval threshold raised to 0.45 (relevant ≈0.6–0.75, off-topic ≈0.39). Tests pin it to 0.25 because they use a weak hashing embedder.
* The free LLM takes 15–40 s per answer (retrieval is ~0.3 s); the UI streams tokens.

## 7. What is NOT done / not verified (be honest in demos)
1. Only the **Act 2025** is loaded. Rules 2026, Finance Act, circulars/notifications, FAQs and the **1961 Act** are not – questions needing them are refused (by design). Their layouts may need chunker tweaks.
2. No eval dataset → no measured precision/recall/faithfulness. Spot checks looked right but **do not claim legal accuracy**. The Act was approved by Claude on automated checks – a human should review.
3. **Docker never built/run.** `docker compose build` was killed before finishing. Docker Desktop is installed at `%LOCALAPPDATA%\Programs\DockerDesktop` (user PATH) – restart VS Code/terminal, start Docker Desktop, then build.
4. Alembic migration generated/applied on SQLite only; Celery never run with real Redis.
5. No real tax configuration; no HRA/TDS-table/set-off logic.
6. Security gaps: JWT in localStorage, no password reset/MFA, in-memory rate limiter, no upload malware scan.
7. UI untested on mobile/non-Chromium; PDF export is browser print; hard-wrapped PDF lines show as short lines in section text.

## 8. Next steps (in order)
1. Ingest Rules 2026 (`--category rules`), Finance Act, CBDT circulars/notifications, FAQs, then the 1961 Act – audit each, fix chunker per layout, spot-check, approve.
2. Enter + verify the 2026-27 tax config (Settings → Tax configurations).
3. Write `backend/eval/dataset.jsonl` from real provisions; run `python -m eval.run_eval eval/dataset.jsonl --llm`; iterate.
4. Get Docker working; test PostgreSQL + Alembic + Redis/Celery.
5. Seed verified old↔new mappings from the official "Utility to check provisions of 1961 vs 2025 Act" on the incometaxindia page.
6. Hardening + mobile pass + AWS EC2 deployment (`docs/DEPLOYMENT.md`).

## 9. Repo map
```
read.md                      original spec
ai.md / REPORT.md            this handoff / progress report
PROJECT_ARCHITECTURE.md  IMPLEMENTATION_STATUS.md  TODO.md
docs/                        USER_GUIDE, SECURITY, LEGAL_DATA_VERIFICATION, DEPLOYMENT
backend/app/{api,llm,rag,ingestion,tax}   backend/tests   backend/eval   backend/alembic
backend/scripts_ingest.py    audit / ingest a PDF from the CLI
frontend/src/{pages,components,lib}
docker-compose.yml  .env.example  start-local.ps1
```
Secrets: `.env` files, `.venv`, `node_modules`, `backend/data` are git‑ignored. Copy `.env.example` → `.env` (Docker) or `backend/.env.local.example` → `backend/.env` (local).
