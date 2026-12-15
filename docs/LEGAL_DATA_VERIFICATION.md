# Legal data verification workflow

1. **Obtain** the official document from an official site (browser download, or allow-listed fetch that obeys robots.txt). Never bypass bot checks, CAPTCHAs or logins.
2. **Audit** – `python scripts_ingest.py audit <file> --category act`: confirm page count, section count, no big gaps in section numbers, no unexpected duplicates, chapter detection.
3. **Ingest** (upload in UI or `scripts_ingest.py ingest`). Status = `pending`; **invisible to chat, explorer, search, comparison.**
4. **Review** in Document Library: spot-check 10+ sections (including provisos and amendments) against the official PDF using Act Explorer / citations; check effective date and source URL.
5. **Approve** (admin). The previous version of the same document becomes `superseded`. Every approval is in the audit log.
6. **Recheck** – Celery beat runs daily (02:30 IST): re-downloads sources; unchanged → `last verified` refreshed; changed → new **pending** version for review (never auto-live).
7. **Tax configurations** – an admin enters slabs/rates from the official Act/Finance Act with a source reference; a *super admin* verifies. Unverified configs are never used. Add boundary tests for the new year.
8. **Old↔new mappings** – added by admins with a source reference; only `verified` ones show a green badge.
9. **Evaluation** – add verified questions to `backend/eval/dataset.jsonl`, run `python -m eval.run_eval eval/dataset.jsonl --llm`; investigate regressions before approving a new version.
