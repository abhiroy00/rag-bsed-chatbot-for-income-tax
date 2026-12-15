# User guide

**Getting started** – open the app, create an account. The very first account becomes *super admin*; later accounts are normal users until a super admin changes their role (Admin → User management).

| Screen | What it does |
|---|---|
| AI Tax Chat | Ask in English / Hindi / Hinglish. Pick the **tax year**. Answers cite sources as `S1`, `S2` – click to read the exact text, page and official link. If the year is unclear the assistant asks instead of guessing. 👍/👎, copy, and PDF (browser print) are under each answer |
| Act Explorer | Browse chapters → sections of the 2025 or 1961 Act (approved documents only) |
| Section Search | Find a section by number or keyword |
| Old vs New Act | Side-by-side sections. A green *Verified mapping* badge appears only for admin-verified mappings; otherwise a warning – numbers never map automatically |
| Notifications | Approved notifications/circulars/FAQs |
| Document Library | Verification dashboard. Admins upload official documents and **Approve**; normal users can upload *private* documents only they can use |
| Tax Calculator | Deterministic calculation, regime comparison, full breakdown, assumptions, source. Works only once a super admin has verified a configuration for that tax year |
| Admin / Settings | Users, ingestion jobs, audit log, usage; runtime settings; tax configuration entry + verification |

**If the chat says "I could not verify this provision…"** the knowledge base has no approved text that supports an answer. It is deliberately not guessing.

**Privacy** – questions and the retrieved passages are sent to APIsFreeLLM, a public free service that logs request metadata. Do not paste other people's personal data or confidential documents.
