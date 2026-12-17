# Deployment

**Local (no Docker):** `./start-local.ps1` (see header for first-run install).
**Docker (AWS EC2, Ubuntu):** install docker + compose plugin → `cp .env.example .env` and set `POSTGRES_PASSWORD`, `JWT_SECRET` (`openssl rand -hex 32`), `CORS_ORIGINS` → `docker compose up -d --build` → open port 80/443 in the security group. Add TLS (certbot or an ALB). Start the worker with `docker compose --profile worker up -d` (needs Redis; runs `app.worker` ingestion + the daily recheck via `celery beat`).
**Backups:** `docker compose exec postgres pg_dump -U taxai taxai | gzip > backup_$(date +%F).sql.gz` daily (cron) and copy the `appdata` volume (uploaded originals + Chroma index; the index can be rebuilt from the originals) to S3.
**Health:** `GET /health`; compose healthchecks on postgres/redis; container healthcheck on the API. Logs: `docker compose logs -f api`.
**Status:** Docker files have not been executed yet in this repo's history – run `docker compose build` first and fix anything it reports.

## Load the ICAI guidance

The four source PDFs and the local vector index live outside Git. After starting the production stack, use the original PDFs to populate the production database and Chroma volume.

To import through the app, sign in as an administrator and open **Document Library & Verification**. Upload each PDF with the `guidance` category and its title from the [ingestion instructions](LEGAL_DATA_VERIFICATION.md#icai-audit-guidance). Enter `Income-tax Act, 1961` in **Act name** for the Section 44AB guidance. Leave that field blank for the other three. Review and approve the versions, then test chat against each document before opening the deployment to its intended users.
