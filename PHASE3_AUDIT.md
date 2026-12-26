# Phase 3A — Repository & Environment Audit

**Audit Date:** 2026-12-23  
**Scope:** Full workspace inspection (`README.md`, `ARCHITECTURE.md`, `SECURITY.md`, `VERIFICATION_REPORT.md`, `docker-compose.yml`, `.env.example`, `.gitignore`, `backend/`, `frontend/`, `eval/`).

---

## 1. Environment Check Results

| Check | Result | Notes |
|---|---|---|
| `.env` present in repo | `False` | Safe; only `.env.example` exists |
| Stray `*.db*` files in workspace | `None` | Clean working tree |
| External LLM API keys in env (`OPENAI_API_KEY`, `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `LLM_API_KEY`) | `None` | Cloud LLM integration is **BLOCKED** until configured |
| Docker / Docker Compose CLI | Not installed | Container deployment is **BLOCKED** on this host |
| Local PostgreSQL (`psql` / `pg_isready`) | Not installed | PostgreSQL runtime testing is **BLOCKED** on this host |

---

## 2. Audit Findings & Fixes Applied

| ID | Severity | Finding | Fix Applied |
|---|---|---|---|
| **3A-1** | **HIGH** | `frontend/Dockerfile` standalone runner (`node server.js`) did not explicitly set `HOSTNAME=0.0.0.0` or define a container `HEALTHCHECK`, which can cause Next.js standalone to bind only to container hostname and block Docker port forwarding. | Added `ENV HOSTNAME=0.0.0.0 PORT=3000` and `HEALTHCHECK` in `frontend/Dockerfile`. |
| **3A-2** | **HIGH** | `/health` endpoint in `backend/app/main.py` did not catch DB connection errors, returning an unhandled failure instead of structured `503`. | Wrapped `/health` DB query in `try/except`, returning HTTP `503` `{"status": "unhealthy", "database": "unavailable"}` when DB is unreachable. |
| **3A-3** | **HIGH** | `backend/app/main.py` & `config.py` did not validate default/weak `SECRET_KEY` when `APP_ENV=production`. | Added `_validate_production_secret(settings)` logging `CRITICAL` on weak/default keys in production and supporting `REQUIRE_STRONG_SECRET=true` to fail fast. |
| **3A-4** | **MEDIUM** | `.gitignore` excluded `*.db` and `*.sqlite` but not SQLite WAL/SHM sidecar files (`*.db-shm`, `*.db-wal`, `*.sqlite-shm`, `*.sqlite-wal`). | Added WAL/SHM ignore patterns to `.gitignore`. |
| **3A-5** | **MEDIUM** | `docker-compose.yml` lacked `restart: unless-stopped` policies and hardcoded Postgres credentials instead of parameterizing `${POSTGRES_USER}`, `${POSTGRES_PASSWORD}`, `${POSTGRES_DB}`. | Added `restart: unless-stopped` and env-var parameterization with local dev defaults in `docker-compose.yml`. |

---

## 3. Verified Security & Config Hygiene
- **Hardcoded Secrets:** None found (`password_hash` and tokens are never serialized; `.env` is absent and gitignored).
- **CORS:** Configured via `CORS_ORIGINS` (`http://localhost:3000,http://127.0.0.1:3000`), not `*`.
- **Debug Mode:** Unhandled exception middleware returns generic `500 Internal server error.` JSON without stack traces.
- **Database Persistence:** `docker-compose.yml` mounts named volume `pgdata:/var/lib/postgresql/data`; `backend/Dockerfile` runs `alembic upgrade head && python scripts/import_dataset.py` on startup.
