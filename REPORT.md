# Progress Report – Income Tax AI Research Assistant (India)
Date: 15 Dec 2026 · Repo: rag-bsed-chatbot-for-income-tax · Technical details: see `ai.md`

## Summary
A working end-to-end prototype exists: users can sign in, a super admin can upload and approve documents, and the chatbot answers tax questions **only from approved documents**, streaming the answer and showing clickable citations. It has been run with the real AI model (APIsFreeLLM) and the real embedding model, and the web UI was exercised in a browser.
**Update (15 Dec 2026, evening): the real Income-tax Act 2025 (as amended by Finance Act 2026, 674 pages) is now loaded and working.** All 536 sections and 16 schedules were extracted and checked against the PDF page by page; test questions (charge of tax, salary, TDS on salary, Hinglish) retrieved and cited the correct sections (s.4, s.15, s.392), and out-of-scope questions were refused. **No formal accuracy measurement has been done yet** (no evaluation question set), so legal accuracy must not be claimed.

## Completed
* **Chatbot / RAG engine** – works out which Act applies (1961 vs 2025) and which tax year from the question, asks a clarifying question if it is unclear, retrieves relevant sections (keyword + semantic search), answers with citations, and replies "could not verify" instead of guessing. Hindi / Hinglish questions are supported. Invented citations and section numbers are detected and flagged. If the AI service is down the app shows an error – it never silently uses another model.
* **Document ingestion** – upload PDF/Word/HTML/Excel/CSV; text extraction, section/chapter detection, duplicate detection, versioning, scanned-page (OCR) support, and an **admin approval step before anything goes live**. Daily re-check of official sources (obeys robots.txt) is written.
* **Tax calculator** – exact (non-AI) calculation with regime comparison, rebate, surcharge, cess, capital-gains rates, deductions, TDS/advance tax, step-by-step breakdown. Rates must be entered and verified by an admin; none are hardcoded.
* **Web app (14 screens)** – login, dashboard, AI chat (streaming, tax-year selector, citations, copy, feedback, history), Act explorer, section search, old-vs-new Act comparison, notifications, document library/verification dashboard, tax calculator, admin, settings.
* **Security** – password hashing, JWT login, role-based access (super admin / admin / CA / user), audit log, rate limiting, upload validation, per-user data isolation, prompt-injection safeguards.
* **Quality** – 78 automated tests passing; live end-to-end run verified; bugs found during testing were fixed.
* **Documentation** – architecture, status, user guide, security notes, legal-data verification workflow, deployment guide, handoff file (`ai.md`).

## Not yet done / risks
| Item | Why it matters |
|---|---|
| Only the Act 2025 is loaded | Rules 2026, Finance Act, CBDT circulars/notifications, FAQs and the 1961 Act are not yet ingested; questions needing them are refused. Each may need small chunker adjustments (official sites block bots → manual browser download) |
| No real 2026-27 tax rates loaded | Must be copied from official sources and verified by an admin; calculator refuses until then |
| No accuracy evaluation | Evaluation tooling is ready but needs a set of verified questions; until then, no accuracy claims |
| Docker deployment unverified | Files written, Docker Desktop now installed, but the image build has not completed yet |
| PostgreSQL / Redis / background worker untested | Currently tested on SQLite only |
| Security gaps | Login token in browser storage, no password reset / 2FA, basic rate limiter |
| Mobile/other-browser UI untested | Tested on desktop Chromium only |

## Next steps
1. ~~Ingest the Income-tax Act 2025~~ **done**. A human reviewer should skim it in Act Explorer (it was approved on automated checks).
2. Ingest Rules 2026, Finance Act, CBDT notifications/circulars, FAQs, and the 1961 Act (manual PDF download → audit → ingest → review → approve).
3. Enter and verify the 2026-27 tax configuration; add boundary tests.
4. Build the verified evaluation question set and measure retrieval/citation accuracy.
5. Finish Docker build; test on PostgreSQL + Redis + worker.
6. Add verified old↔new section mappings.
7. Security hardening and mobile pass; then AWS EC2 deployment.

## Note
This is a research/information assistant, not a substitute for a Chartered Accountant. The AI provider (APIsFreeLLM) is a free public service that logs request metadata – no confidential or third-party personal data should be entered.
