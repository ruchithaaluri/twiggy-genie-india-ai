# Phase 3 — Release Readiness Report

**Project:** Twiggy + Genie — AI Food Ordering Ecosystem (India AI Open Round 2)  
**Assessment Date:** 2026-12-23  
**Actual Execution Environment:** Windows 11 host (`Python 3.11.0`, `Node v24.14.1`, SQLite test/dev engine, Google Chrome via `playwright-1.66.1`). Docker, PostgreSQL server, and cloud LLM API keys were **not** present on this host.

---

## 1. Competition Requirement Status Matrix

Allowed statuses: `VERIFIED` | `PARTIALLY VERIFIED` | `NOT VERIFIED` | `BLOCKED` | `FAILED`

| Requirement | Status | Evidence & Commands Used |
|---|---|---|
| **M1 — Authentication, Profile & `/api/eval/token`** | `VERIFIED` | `pytest tests/test_auth_and_profile.py` (3/3 passed), `test_expired_and_tampered_jwt_tokens_rejected`, Chrome E2E steps 2–6 & 19 (`scripts/browser_e2e_verify.py`). |
| **M2 — Twiggy Commerce API, ETA & Order Lifecycle** | `VERIFIED` | `pytest tests/test_commerce_and_lifecycle.py` (3/3 passed), `alembic upgrade head` + `scripts/import_dataset.py` (`120` restaurants, `3,000` dishes), Chrome E2E steps 7–9 & 17–18. |
| **M3 — Remote MCP Server (`/mcp`, Streamable HTTP, Bearer Auth, 8 Tools)** | `VERIFIED` | `pytest tests/test_mcp_server.py` (2/2 passed via official `streamable_http_client` + `ClientSession` against live Uvicorn `/mcp`), plus `scripts/test_mcp_client.py`. |
| **M3-Sec — Confirmation Token Security & Idempotency** | `VERIFIED` | `test_guardrail_5_confirmation_security`, `test_concurrent_duplicate_order_placement_single_success`, `test_dataset_imported_and_full_order_lifecycle`. |
| **M4 — Genie AI Agent (Deterministic Structured MCP Planner)** | `VERIFIED` | `pytest tests/test_genie_agent.py` (4/4 passed) & `eval/run_eval.py` (**44/44 passed**, 4.17 avg tool calls, 384.17 ms avg latency, `local_structured` mode). |
| **M4 — Genie AI Agent (Cloud LLM Inference)** | `BLOCKED` | No cloud LLM API key (`LLM_API_KEY` / `OPENAI_API_KEY` / `GEMINI_API_KEY` / `ANTHROPIC_API_KEY`) configured on this host (`eval/live_llm_report.json`). LangGraph + `StructuredTool` + `/mcp` loop is `PARTIALLY VERIFIED` via local OpenAI-compatible mock (`test_langgraph_llm_pipeline.py`, 2/2 passed). |
| **M5 — 6 Safety Guardrails & Adversarial Security** | `VERIFIED` | `test_guardrails.py` (6/6 passed), `test_security_adversarial.py` (6/6 passed), `test_unit_services.py` (4/4 passed), `docs/PHASE3_SECURITY_REPORT.md`. |
| **M6 — Reproducible Automated Evaluation (40 Intents + Adversarial)** | `VERIFIED` | `backend/.venv/Scripts/python.exe eval/run_eval.py --out eval` → **44/44 (100.0%)**, `0` allergen/diet/budget/confirmation violations (`eval/report.json`, `eval/report.md`), deterministic `local_structured` mode. |
| **Genie Web Application (12 Screens + Live Cart + SSE)** | `VERIFIED` | `npm run build --prefix frontend` (exit 0) + `scripts/browser_e2e_verify.py` in real Google Chrome: **12/12 checkpoints (19 steps) passed**, `0` console errors, `0` page errors, `0` HTTP 5xx, 9 screenshots in `docs/screenshots/`. |
| **Docker Compose & Live PostgreSQL Deployment** | `BLOCKED` | Docker & PostgreSQL are not installed on this host (`docs/DOCKER_POSTGRES_VERIFICATION.md`). Compose file, Dockerfiles, and Alembic PostgreSQL migrations (`0001`, `0002`) are statically audited & fixed. |
| **Interactive MCP Inspector GUI** | `NOT VERIFIED` | Programmatic external client verified via official `mcp` SDK (`test_mcp_server.py`, `test_mcp_client.py`); browser-based MCP Inspector UI not launched. |
| **Public GitHub Repository Release** | `NOT VERIFIED` | Workspace is not initialized as a git repo yet; per brief rules, do not publish publicly until brief unlock is confirmed. |

---

## 2. Observed Test & Evaluation Summary

| Suite | Command | Result |
|---|---|---|
| Full Backend Suite | `cd backend; .\.venv\Scripts\python.exe -m pytest -v` | **30 / 30 passed** (`39.23s`) |
| M6 Deterministic Eval (`local_structured`) | `backend\.venv\Scripts\python.exe eval\run_eval.py --out eval` | **44 / 44 passed** (`0` violations, `4.17` tools/intent, `384.17 ms` avg) |
| Chrome Browser E2E | `backend\.venv\Scripts\python.exe scripts\browser_e2e_verify.py` | **12 / 12 checkpoints passed** (`0` console/page/5xx errors, 9 PNGs) |
| Frontend Build | `npm run build --prefix frontend` | **Passed** (`0` TS/build errors) |
| Cloud LLM Eval | `eval/live_llm_report.json` | **BLOCKED** (missing API key) |
| Docker + PostgreSQL Run | `docs/DOCKER_POSTGRES_VERIFICATION.md` | **BLOCKED** (Docker/Postgres unavailable) |

---

## 3. Known Limitations & Remaining Risks

1. **Cloud LLM Behavioral Variance Untested Live:** While backend guardrails prevent unsafe orders regardless of LLM behavior, real cloud LLM tool-choice accuracy and latency (`gpt-4o-mini` / `gemini-2.0-flash`) have not yet been measured end-to-end with a live API key.
2. **PostgreSQL Runtime Differences:** SQLite was used for local test execution; PostgreSQL `with_for_update()` locking and `psycopg` connection pooling in `docker-compose.yml` need live execution on a Docker host.
3. **In-Memory Rate Limiter:** `InMemoryRateLimiter` in `app/main.py` is single-process; multi-worker deployments should place rate limiting at the reverse proxy or Redis layer.
4. **Operating Hours Default:** `ENFORCE_OPERATING_HOURS` defaults to `false` so automated grading outside `10:00-23:00` IST succeeds on `R001`/`D0001`; `is_open: false` restaurants are always rejected.

---

## 4. Exact Steps Before Competition Submission

1. **On a Docker-enabled host with a Cloud LLM API key:**
   ```bash
   cp .env.example .env
   # Set SECRET_KEY (>=32 random chars), LLM_PROVIDER, LLM_MODEL, LLM_API_KEY
   docker compose config
   docker compose up --build -d
   docker compose exec postgres psql -U twiggy -d twiggy_genie -c "SELECT COUNT(*) FROM restaurants; SELECT COUNT(*) FROM dishes;"
   python backend/scripts/test_mcp_client.py --base-url http://localhost:8000
   python eval/run_eval.py --out eval
   ```
2. **Review `eval/report.json`** after the cloud LLM run and update `eval/live_llm_report.md` with observed provider metrics.
3. **Initialize Git & Push Publicly (only after verifying brief unlock timing):**
   ```bash
   git init
   git status   # Confirm NO .env, NO *.db*, NO secrets are staged
   git add .
   git commit -m "Twiggy + Genie: India AI Open Round 2 submission"
   git remote add origin <public-github-repo-url>
   git push -u origin main
   ```
