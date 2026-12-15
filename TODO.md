# TODO
1. ~~Real Act 2025 ingestion + chunker tuning~~ **done** (see IMPLEMENTATION_STATUS.md). Next documents: Rules 2026 (`--category rules`), Finance Act, CBDT circulars/notifications, FAQs, and the Income-tax Act 1961 (needed for historical/AY queries – currently refused).
2. Enter + verify the 2026-27 tax configuration (Settings screen) from the official Act text (Chapter on rates; Finance Act 2026 schedule); add boundary tests.
3. Build `backend/eval/dataset.jsonl` from real provisions (≥50 verified Q&A incl. unanswerable) and run `python -m eval.run_eval eval/dataset.jsonl --llm`.
4. Docker: restart terminal so `docker` is on PATH → `docker compose build` (never completed) → `up`; Alembic on PostgreSQL; Celery with Redis.
5. Old↔new mapping: the official "Utility to check provisions of 1961 Act vis-a-vis 2025 Act" on the same incometaxindia page – use it to seed verified mappings.
6. Cosmetic: re-join hard-wrapped PDF lines in section text; table rendering for long tables (s.393 is a 41k-char table).
7. Hardening: httpOnly-cookie auth, password reset, Redis rate limiter, cross-encoder reranker, async uploads via Celery, mobile UI pass.
