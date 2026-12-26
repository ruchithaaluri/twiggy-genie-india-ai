# Phase 3C — Docker & PostgreSQL Deployment Verification

**Status:** `BLOCKED`  
**Date:** 2026-12-23

---

## 1. Execution Status & Reason

Live multi-container Docker and PostgreSQL deployment could **not** be executed on this workstation because neither Docker (`docker`, `docker-compose`) nor PostgreSQL (`psql`, `pg_isready`) is installed in this environment.

In accordance with verification rules, no container build logs, PostgreSQL query outputs, or container restart tests were fabricated.

---

## 2. Static & Runtime Pre-Checks Completed

- Reviewed [docker-compose.yml](../../docker-compose.yml), [backend/Dockerfile](../../backend/Dockerfile), [frontend/Dockerfile](../../frontend/Dockerfile), and Alembic migrations ([0001_initial_schema.py](../../backend/alembic/versions/0001_initial_schema.py), [0002_add_performance_indexes.py](../../backend/alembic/versions/0002_add_performance_indexes.py)).
- Fixed `frontend/Dockerfile` to set `ENV HOSTNAME=0.0.0.0 PORT=3000` and a container `HEALTHCHECK`.
- Parameterized PostgreSQL credentials and added `restart: unless-stopped` in `docker-compose.yml`.
- Updated `/health` in `backend/app/main.py` to return HTTP `503` when the database is unreachable.
- Executed `alembic upgrade head` (`0001` + `0002`) and `scripts/import_dataset.py` (`120` restaurants, `3,000` dishes) against SQLite on this host.

---

## 3. Exact Commands for Verification on a Docker-Enabled Host

```bash
# 1. Configure environment
cp .env.example .env
# Edit .env and set a strong >=32-char SECRET_KEY (and optional LLM_PROVIDER / LLM_API_KEY)

# 2. Validate compose configuration
docker compose config

# 3. Build and start PostgreSQL, Backend + /mcp, and Frontend
docker compose up --build -d

# 4. Verify container health checks
docker compose ps
curl -f http://localhost:8000/health
curl -f http://localhost:3000/

# 5. Verify Alembic migrations and dataset counts inside PostgreSQL
docker compose exec postgres psql -U twiggy -d twiggy_genie -c "SELECT COUNT(*) AS restaurants FROM restaurants; SELECT COUNT(*) AS dishes FROM dishes;"

# 6. Run external MCP client end-to-end verification against containerized /mcp
python backend/scripts/test_mcp_client.py --base-url http://localhost:8000

# 7. Verify data persistence across container restarts
docker compose restart postgres backend
docker compose exec postgres psql -U twiggy -d twiggy_genie -c "SELECT COUNT(*) FROM orders;"

# 8. Inspect logs (verify zero errors and zero leaked secrets)
docker compose logs --tail=100 backend frontend postgres

# 9. Test DB recovery (stop postgres, confirm /health returns 503, restart postgres, confirm /health returns 200)
docker compose stop postgres
curl -i http://localhost:8000/health
docker compose start postgres
sleep 5
curl -i http://localhost:8000/health
```
