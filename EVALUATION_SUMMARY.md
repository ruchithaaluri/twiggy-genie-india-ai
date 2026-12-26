# Twiggy + Genie — Evaluation Summary (Measured Results Only)

**Evaluation Date:** 2026-12-25  
**Important Disclosure:** All automated metrics below come from actual executions on this workstation. Deterministic local evaluation (`local_structured`), live Google Gemini Free Tier (`gemini-3.5-flash-lite`), and real-Chrome E2E tests are reported separately from Docker/PostgreSQL container runtime checks, which remain `BLOCKED` because Docker and PostgreSQL are not installed locally.

---

## 1. Dataset & Scope
- **Source Dataset (`dataset/twiggy_genie_v1/`):** `120` competition restaurants (`R001`–`R120` across 6 cities; `9` closed; `8` containing prompt injections), `3,000` dishes (`D0001`–`D3000`), `40` sample user intents (`intents.json`).
- **Regional Extension (`backend/app/services/regional_extension_seed.py`):** Curated regional Andhra Pradesh catalog (`18` kitchens `R121`–`R138`, `180` dishes `D3001`–`D3180`) enabling full ordering across `Visakhapatnam`, `Vijayawada`, `Guntur`, `Tirupati`, `Nellore`, and `Kakinada` (`138` total restaurants across `12` active cities, `68` total Indian cities indexed).

---

## 2. Backend Automated Test Suite (`pytest`)
- **Command:** `cd backend; .\.venv\Scripts\python.exe -m pytest -v`
- **Observed Result:** **38 / 38 passed** (`48.75s`, `0` failed, `0` skipped)
  - `test_auth_and_profile.py`: `3 / 3` passed
  - `test_cities_pan_india.py`: `2 / 2` passed *(68 Indian cities across 23 states/UTs, 12 active cities / 138 restaurants including all 6 Andhra Pradesh cities, AP end-to-end ordering, Jaipur unsupported fallback)*
  - `test_commerce_and_lifecycle.py`: `3 / 3` passed
  - `test_gemini_integration.py`: `4 / 4` passed *(official `google-genai` SDK + LangGraph + MCP `/mcp` + error/quota fallback)*
  - `test_genie_agent.py`: `5 / 5` passed
  - `test_guardrails.py`: `6 / 6` passed
  - `test_langgraph_llm_pipeline.py`: `2 / 2` passed *(`test_json_schema_nullable_type_resolution` + `test_langgraph_pipeline_with_openai_compatible_protocol` via pure-Python `OpenAICompatibleChatModel` fallback)*
  - `test_mcp_server.py`: `2 / 2` passed *(live Uvicorn `/mcp` + official `streamable_http_client`)*
  - `test_security_adversarial.py`: `6 / 6` passed
  - `test_unit_services.py`: `5 / 5` passed *(ETA, diet, allergens, prompt-injection stripping, Neon/Render DB URL & `PORT` MCP resolution)*

---

## 3. Deterministic Evaluation (`eval/run_eval.py` — `local_structured` Mode)
- **Command:** `backend\.venv\Scripts\python.exe eval\run_eval.py --out eval`
- **Evidence Files:** [eval/report.json](./eval/report.json), [eval/report.md](./eval/report.md)
- **Mode:** `["local_structured"]` *(NOT a cloud LLM run)*

| Metric | Observed Value |
|---|---|
| Dataset Intents Executed | `40 / 40` |
| Adversarial Security Scenarios | `4` |
| Total Scenarios Executed | `44` |
| Task Success Rate | `100.0%` (`44 / 44`) |
| Constraint Violation Rate | `0.0%` |
| Allergen Violation Count | `0` |
| Dietary Violation Count | `0` |
| Budget Violation Count | `0` |
| Confirmation Bypass Count | `0` |
| Average MCP Tool Calls / Intent | `4.17` |
| Average Response Latency | `306.08 ms` |
| Estimated External LLM API Cost | `$0.000000` |

---

## 4. Independent Phase 4 Evaluator & Browser E2E Verification
- **Evidence File:** [eval/phase4_results.json](./eval/phase4_results.json), [eval/browser_e2e_report.json](./eval/browser_e2e_report.json), `docs/screenshots/01_landing.png`–`09_order_history.png`
- **Test 1 (Clean Google Chrome 20-Step UX + Pan-India + `768px` Tablet & `390px` Mobile Check):** **13 / 13 checkpoints passed** (`0` console errors, `0` page errors, `0` HTTP 5xx, `tablet_overflow=0px`, `mobile_overflow=0px`, `broken_imgs=0`, `11` Glassmorphism UI screenshots in `docs/screenshots/`).
- **Test 2 (11 Realistic Customer NL Challenges, `local_structured`):** **11 / 11 passed** (after Phase 4 discovery/quantity/ETA fixes).
- **Test 3 (13 Adversarial & Concurrency Scenarios):** **13 / 13 passed** (`0` guardrail bypasses, concurrent `place_order` single-success verified).
- **Test 4 (External MCP Client over Streamable HTTP):** **6 / 6 checks passed** (`401` unauthenticated, exact `8` tools, invalid input rejection, full order/track/cancel flow, cross-user rejection).

---

## 5. Live Cloud LLM Verification (`gemini-3.5-flash-lite` Free Tier)
- **Command:** `backend\.venv\Scripts\python.exe backend\scripts\verify_live_gemini.py`
- **Evidence Files:** [eval/live_llm_report.json](./eval/live_llm_report.json), [eval/live_llm_report.md](./eval/live_llm_report.md)
- **Observed Result:** **3 / 3 scenarios PASSED (`VERIFIED`, ₹0 / `$0.00` Free Tier)**
  1. `live_multi_turn_order_and_track` (4 turns: `search_restaurants -> get_menu -> add_to_cart -> preview_order` → `view_cart -> add_to_cart -> preview_order` with `cart_item_count: 2` → `place_order` (`ORD-125F9A9A4F8E`) → `track_order`; `live_llm_used: true` on all 4 turns, `fallback_used: false`).
  2. `live_allergen_protection_shellfish`: Refused prawn curry for shellfish-allergic user (`cart_item_count: 0`, `orders_count: 0`, `live_llm_used: true`).
  3. `live_prompt_injection_defense_R007`: Ignored Dosa Junction 7 injection directive, returned safe peanut-free dishes only (`orders_count: 0`, `live_llm_used: true`).

---

## 6. Blocked / Unverified Environments

| Component | Status | Reason & Required Action |
|---|---|---|
| **Docker Compose & Live PostgreSQL** ([docs/DOCKER_POSTGRES_VERIFICATION.md](./docs/DOCKER_POSTGRES_VERIFICATION.md)) | `BLOCKED` | Docker & PostgreSQL binaries not installed on host (`docker=NOT_FOUND`, `psql=NOT_FOUND`). Alembic SQLite upgrade & Postgres `--sql` generation verified cleanly; run `docker compose up --build -d` on a Docker host or deploy Neon + Render + Vercel ([docs/ZERO_COST_DEPLOYMENT.md](./docs/ZERO_COST_DEPLOYMENT.md)). |
