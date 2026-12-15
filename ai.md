# ai.md – Handoff notes (work done with Claude Code, as of 2026-12-15)

Project: **Income Tax AI Research Assistant – India** (RAG chatbot). Spec: `read.md`.
Read this first, then `IMPLEMENTATION_STATUS.md` (status table) and `PROJECT_ARCHITECTURE.md` (design).

## 1. What exists now

| Layer | Where | State |
|---|---|---|
| Backend (FastAPI, SQLAlchemy, Alembic) | `backend/app` | Working. **75 tests pass** |
| RAG engine | `backend/app/rag` | Working with synthetic documents; **never run on the real Act** |
| LLM provider (APIsFreeLLM) | `backend/app/llm` | Verified live (chat + streaming) |
| Ingestion + approval workflow + scheduled recheck | `backend/app/ingestion`, `backend/scripts_ingest.py` | Working (tested with mocks / synthetic files) |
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

## 6. What is NOT done / not verified (be honest in demos)
1. **Real Income‑tax Act 2025 has never been ingested.** Chunker regexes are tuned on synthetic text and a generated PDF only.
2. **Docker never built/run.** `docker compose build` was started but killed (torch layers are slow). Docker Desktop is installed at `%LOCALAPPDATA%\Programs\DockerDesktop` – its `docker.exe` is on the *user* PATH, so **restart VS Code/terminal** to pick it up; Docker Desktop must be running.
3. Alembic migration was generated/applied on SQLite only, not PostgreSQL. Celery never run with real Redis.
4. No eval dataset → no measured retrieval precision/recall/faithfulness on real law. **Do not claim legal accuracy.**
5. No real tax configuration; no HRA/TDS-table/set-off logic (only generic slab/rebate/surcharge/cess/CG-rate/deduction-limit engine).
6. Security gaps: JWT in localStorage, no password reset/MFA, in-memory rate limiter, no upload malware scan (`docs/SECURITY.md`).
7. UI untested on mobile widths and non‑Chromium browsers; PDF export is browser print.
8. Reranker is heuristic; BM25 index is rebuilt per query (fine for demo, slow for a full Act + rules).

## 7. Next steps (in order)
1. **Download the Act PDF in a browser** → `cd backend; .venv\Scripts\python scripts_ingest.py audit "<pdf>" --category act` → fix chunker on real output (look at: missing section numbers, duplicates, chapter detection, tables/schedules, 80C‑style alphanumerics) → `ingest` with `--act "Income-tax Act, 2025" --effective-from 2026-04-01 --source-url …` → spot‑check 10+ sections in Act Explorer → approve. Repeat for Rules 2026, Finance Act, CBDT circulars/notifications, official FAQs (and the 1961 Act for historical queries).
2. Enter + verify the 2026‑27 tax config from the official text (Settings → Tax configurations); add boundary-condition tests for the real numbers.
3. Write `backend/eval/dataset.jsonl` (verified questions + expected sections incl. unanswerable ones); run `python -m eval.run_eval eval/dataset.jsonl --llm`; iterate on chunking/retrieval until metrics are acceptable.
4. Get Docker working: restart terminal → `docker compose build` → `docker compose up -d` → test login/upload/chat against Postgres + Alembic; test the `worker` profile with Redis.
5. Add verified old↔new section mappings (Old vs New Act screen is ready for them).
6. Hardening: httpOnly‑cookie auth, password reset, Redis rate limiter, BM25 cache, cross‑encoder reranker, async uploads via Celery, mobile pass, real PDF export.
7. Deployment to AWS EC2 per `docs/DEPLOYMENT.md` (TLS, backups) – only after 1–4.

## 8. Repo map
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
