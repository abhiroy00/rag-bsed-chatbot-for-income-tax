# TODO
1. **Download the real Income-tax Act 2025 PDF in a browser → `scripts_ingest.py audit` → tune chunker → ingest → approve.** (official sites block bots)
2. Enter + verify the 2026-27 tax configuration (Settings screen) from official text; add boundary tests.
3. Fill `backend/eval/dataset.jsonl` with verified Q&A; run `python -m eval.run_eval`.
4. Run `docker compose build/up` once Docker is on PATH; run Alembic on PostgreSQL; test Celery with Redis.
5. Add verified old↔new section mappings.
6. Hardening: httpOnly-cookie auth, password reset, Redis rate limiter, BM25 index cache, cross-encoder reranker, async uploads via Celery, mobile UI pass.
