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

## ICAI audit guidance

Use the `guidance` category for ICAI publications. The index groups passages by physical PDF page, including any front matter, so citations point to the page in the PDF viewer. Link guidance to an Income-tax Act only when that Act governs the document. The 2025 revision of the section 44AB guidance covers the Income-tax Act, 1961.

Run the import from `backend` with the same database and Chroma settings as the chatbot. Set `AUDIT_PDF_DIR` to the folder containing the four PDFs. For a fresh default local database, create `backend/data` first.

```sh
ICAI_PUBLISHER='The Institute of Chartered Accountants of India (ICAI)'
python scripts_ingest.py ingest "$AUDIT_PDF_DIR/Guidance Note on audit of Banks.pdf" \
  --category guidance --source-name "$ICAI_PUBLISHER" --title 'Guidance Note on Audit of Banks (2023 Edition)'
python scripts_ingest.py ingest "$AUDIT_PDF_DIR/Revised CARO 2020.pdf" \
  --category guidance --source-name "$ICAI_PUBLISHER" \
  --title 'Guidance Note on the Companies (Auditor’s Report) Order, 2020 (Revised 2022 Edition)'
python scripts_ingest.py ingest "$AUDIT_PDF_DIR/GN on IFC.pdf" \
  --category guidance --source-name "$ICAI_PUBLISHER" \
  --title 'Guidance Note on Audit of Internal Financial Controls Over Financial Reporting'
python scripts_ingest.py ingest "$AUDIT_PDF_DIR/GN on Tax Audit 2025.pdf" \
  --category guidance --source-name "$ICAI_PUBLISHER" --act 'Income-tax Act, 1961' \
  --title 'Guidance Note on Tax Audit under Section 44AB of the Income-tax Act, 1961 (Revised 2025)'
```

Review the imported pages and approve the versions in Document Library & Verification to make them available in chat.
