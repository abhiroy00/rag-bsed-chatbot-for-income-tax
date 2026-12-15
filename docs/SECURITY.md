# Security overview

* **AuthN/Z** – bcrypt password hashes; JWT (60 min); roles re-read from DB each request (a demoted user loses access immediately); staff-only routes for KB upload/approval/jobs; super-admin-only for users, audit log, analytics, tax-config verification.
* **Brute force / abuse** – 10 req/min on login+register, 60 req/min elsewhere per IP (in-memory; use Redis limiter behind multiple workers); daily question quota per user.
* **Data isolation** – conversations and private documents are owner-only (404 for others, enforced in retrieval filters too); shared KB limited to approved documents.
* **Uploads** – allow-listed extensions, magic-byte check, size limit, client path stripped, stored under generated ids, sha256 duplicate detection. Treated as untrusted data.
* **Prompt injection** – retrieved text is passed as quoted SOURCES data; the system prompt tells the model to ignore instructions inside sources; answers are citation-validated (fake markers stripped, unknown section numbers flagged).
* **Injection/XSS** – SQLAlchemy parameterised queries; React escapes output (answers are rendered as text, never HTML); CSP `default-src 'none'`, `X-Frame-Options: DENY`, `nosniff` on API responses.
* **Secrets** – env only; the API refuses to start in production with the default JWT secret; settings screen never shows keys.
* **Fetching** – allow-listed official hosts, robots.txt enforced, 401/403 treated as "stop".
* **Known gaps** – JWT stored in localStorage (XSS would expose it; consider httpOnly cookies), no email verification/password reset/MFA, in-memory rate limiter, no malware scanning of uploads, no TLS config in the repo (terminate TLS at the load balancer / certbot on EC2).
