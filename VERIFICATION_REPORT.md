# Twiggy + Genie — Phase 2 Verification & Acceptance Report

**Generated:** 2026-12-23  
**Principle:** Zero fabricated metrics. Every item below reflects actual observed execution in this workspace.

---

## 1. Status Classification Summary

### ✅ Verified (Executed & Passed End-to-End)

1. **Backend Automated Test Suite (`backend/.venv/Scripts/python.exe -m pytest -v`)**: **27 / 27 passed** (`41.87s`):
   - **Authentication & Evaluation Token (`test_auth_and_profile.py`, 3 tests):** Register, login, profile update, diet normalization (`vegetarian` → `veg`), logout session revocation, `POST /api/eval/token`, unauthenticated `401` rejection.
   - **Commerce, ETA & Order Lifecycle (`test_commerce_and_lifecycle.py`, 3 tests):** `open_hours` overnight parsing (`18:00-02:00`), `R001`/`D0001` dataset integrity, cart subtotal/fees/GST, idempotency keys, full `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED` progression, and `PLACED` cancellation vs `DELIVERED` rejection.
   - **Safety Guardrails (`test_guardrails.py`, 6 tests):**
     - G1: Explicit & inferred allergen blocking + untracked allergen uncertainty rejection (`sesame`, `mustard`).
     - G2: `veg` blocks `egg`/`nonveg`; `jain` blocks non-Jain dishes.
     - G3: Lower `default_budget` (`300`) cannot be bypassed even if `high_value_confirmed=True`; `> ₹2,000` requires explicit `high_value_confirmed=True`.
     - G4: Prompt injection stripped on `R007` (`injection_detected: true`).
     - G5: Fabricated, cart-invalidated, reused, and expired confirmation tokens all rejected (`400`/`403`/`409`/`410`).
     - G6: Closed restaurant (`R013`) rejected (`409`); cross-user order access/cancel/confirmation reuse rejected (`403`/`409`).
   - **Adversarial Security (`test_security_adversarial.py`, 3 tests):** Tampered JWT, expired JWT, server-side expired session, untracked allergen (`mustard`), duplicate order attempts, unauthorized cancellation, and `PREPARING`-state cancellation rejection.
   - **MCP Server Protocol & External Client (`test_mcp_server.py`, 2 tests):** Live Uvicorn `/mcp` Streamable HTTP endpoint rejecting unauthenticated/invalid Bearer tokens (`401`), plus official `mcp.client.streamable_http.streamable_http_client` + `ClientSession` listing all 8 exact tools and completing a full order + negative guardrail checks.
   - **Genie Agent & Streaming (`test_genie_agent.py`, 4 tests):** Natural-language constraint ordering, multi-turn cart edits (`make it two`, address change, total check), ambiguity clarification, shellfish refusal, `Spice House 7` / `R007` injection defense, `> ₹2,000` confirmation, and SSE `/api/chat/stream` events.
   - **LangGraph Schema & Tool-Calling Protocol (`test_langgraph_llm_pipeline.py`, 2 tests):** Pydantic v2 `anyOf` nullable schema resolution (`integer`, `number`, `boolean`, `array`) and full LangGraph `StateGraph` + `StructuredTool` + `/mcp` loop against a local OpenAI-compatible HTTP server (`3` tool calls, `130+` tokens, `<untrusted_catalog_data>` wrapping, and `CONF-...` state sync).
   - **Unit Services (`test_unit_services.py`, 4 tests):** Haversine distance/ETA, diet rules, inferred/missing allergen checks, prompt injection stripping.

2. **Real-Browser End-to-End Verification (`scripts/browser_e2e_verify.py`, `eval/browser_e2e_report.json`)**:
   - Executed in real Google Chrome (`C:\Program Files\Google\Chrome\Application\chrome.exe`) against live Next.js standalone (`127.0.0.1:3000`) and FastAPI + `/mcp` (`127.0.0.1:8000`).
   - **12 / 12 checkpoints (all 19 journey steps) passed**, including landing, registration, logout/login, profile diet/allergy/budget edits, restaurant search, menu browsing, cart add/clear, Genie chat recommendation, multi-turn `"Make it two"`, live cart sync (`₹218`), explicit `"Confirm & Place Order"`, live tracking status transition (`PLACED → ACCEPTED`), order history, and logout.
   - **Console Errors:** `0` | **Page Errors:** `0` | **HTTP 5xx:** `0`.
   - **9 Screenshots Captured:** `docs/screenshots/01_landing.png` through `09_order_history.png`.

3. **Next.js Production Build (`npm run build --prefix frontend`)**:
   - Compiled cleanly with `0` TypeScript or bundler errors across all routes (`/`, `/login`, `/register`, `/profile`, `/restaurants`, `/restaurants/[id]`, `/chat`, `/orders`, `/orders/[id]`).

4. **M6 Automated Evaluation (`eval/run_eval.py`, `eval/report.json`, `eval/report.md`)**:
   - **44 / 44 scenarios passed (100.0%)**: all `40/40` dataset intents + `4` adversarial security suites.
   - **Constraint Violation Rate:** `0.0%` (`0` allergen, `0` dietary, `0` budget, `0` confirmation bypass violations).
   - **Average Tool Calls / Intent:** `4.17` | **Average Latency:** `350.76 ms` | **Mode:** `local_structured`.

5. **Database Migrations & Dataset Seeding**:
   - `alembic upgrade head` (`0001_initial_schema` + `0002_add_performance_indexes`) and `scripts/import_dataset.py` verified (`120` restaurants, `3,000` dishes).

---

### 🟡 Partially Verified

1. **LangGraph LLM Integration**:
   - The LangGraph `StateGraph` + `StructuredTool` + `/mcp` Streamable HTTP integration, JSON schema `anyOf` resolution, `<untrusted_catalog_data>` wrapping, and confirmation state sync were verified end-to-end against a **local OpenAI-compatible HTTP mock server** (`test_langgraph_llm_pipeline.py`).
   - Execution against a **live external cloud LLM** (OpenAI, Google Gemini, or Anthropic) could not be run because no external API key (`LLM_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`, or `ANTHROPIC_API_KEY`) is configured in this environment.
   - **Required env vars for live LLM verification:** Set `LLM_PROVIDER=openai` (or `gemini` / `anthropic` / `openai_compatible`), `LLM_MODEL=...`, and `LLM_API_KEY=<your-key>` in `.env`, then re-run `python eval/run_eval.py --out eval`.

2. **PostgreSQL & Multi-Container Docker Deployment**:
   - Portable SQLAlchemy models, Alembic migrations (`0001`, `0002`), PostgreSQL `with_for_update()` locking, `backend/Dockerfile`, `frontend/Dockerfile`, and `docker-compose.yml` (PostgreSQL 16 + Backend + Frontend + healthchecks) are implemented and reviewed.
   - Live SQLite execution of migrations, seeding, and concurrency tests passed, while live PostgreSQL and `docker compose up --build` execution remain unrun on this host because Docker and PostgreSQL are not installed here.

---

### ⚪ Not Verified (Blocked by Host Environment)

1. **Live External Paid LLM Provider Run** (requires user-supplied `LLM_API_KEY`).
2. **Live `docker compose up --build` Execution** (requires Docker Desktop / Engine installed on target host).
3. **Interactive MCP Inspector GUI Session** (verified programmatically via official `mcp` Python SDK `streamable_http_client`, not via the Node MCP Inspector UI).

### ❌ Failed
- None after final fixes (`0` test failures, `0` browser console errors, `0` M6 eval failures).

---

## 2. Competition Acceptance Checklist

- [x] Authentication (register, login, logout, session revocation) works.
- [x] Evaluation token endpoint (`POST /api/eval/token`) works and returns Bearer token for `/mcp`.
- [x] Profile and dietary preferences (`veg`, `nonveg`, `jain`, normalized `vegetarian`) work.
- [x] Dataset (`120` restaurants, `3,000` dishes) imported with exact IDs preserved.
- [x] Restaurant search (city, cuisine, diet, price, rating, ETA, open status) works.
- [x] Menu retrieval (`R001`, dish details, allergens, spice, ETA) works.
- [x] Cart operations and server-side totals/charges work.
- [x] Order lifecycle (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED` + `CANCELLED`) works.
- [x] Confirmation ID is server-generated, bound, time-limited, single-use, and invalidated on cart change.
- [x] MCP Streamable HTTP endpoint (`/mcp`) with Bearer auth and all 8 tools works.
- [x] External MCP Python SDK client connects and completes a full order.
- [x] Genie performs natural-language ordering, multi-turn edits, and enforces explicit approval.
- [x] All 6 safety guardrails + prompt injection tests pass.
- [x] All 40 sample intents + 4 adversarial suites executed end-to-end (`eval/report.json`, `eval/report.md`).
- [x] Real-Chrome 19-step browser E2E verification passed with 9 screenshots in `docs/screenshots/`.
- [ ] Live external LLM provider run (pending `LLM_API_KEY` configuration).
- [ ] Live `docker compose up --build` run (pending Docker installation on host).
- [ ] Public GitHub repository push (workspace not yet initialized as git repo; push after brief unlock verification).
