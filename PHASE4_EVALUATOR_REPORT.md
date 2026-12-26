# Phase 4 — Independent Competition Evaluator Report

**Evaluator Persona:** Independent India AI Open Round 2 Competition Evaluator  
**Evaluation Date:** 2026-12-23  
**Overall Verdict:** `PARTIAL` (Core platform, MCP server, deterministic agent, guardrails, and web UI **PASS**; real cloud LLM & Docker/PostgreSQL runtime remain **BLOCKED** by host environment)

---

## 1. Executive Summary

An independent end-to-end evaluation was conducted across first-time customer UX (Test 1), natural-language conversation challenges (Test 2), adversarial safety & concurrency attacks (Test 3), external MCP Streamable HTTP integration (Test 4), cold-start documentation quality (Test 5), and competition presentation (Test 6).

During Test 2 and Test 3, the evaluator uncovered **7 reproducible defects** (6 natural-language intent/context bugs in `local_structured` mode and 1 SQLite concurrency `IntegrityError` handling defect during simultaneous `place_order` calls, plus 2 minor `README.md` documentation inaccuracies). Every reproducible defect was patched in place with regression tests added, and all tests were re-run after final edits.

---

## 2. Test Environment

- **OS / Runtime:** Windows 11, Python `3.11.0`, Node.js `v24.14.1`
- **Browser:** Real Google Chrome (`C:\Program Files\Google\Chrome\Application\chrome.exe`) driven by `playwright-1.66.1` against live Next.js standalone (`127.0.0.1:3000`) and FastAPI + `/mcp` (`127.0.0.1:8000`)
- **Database Tested:** SQLite (`twiggy_genie_v1` dataset: `120` restaurants, `3,000` dishes)
- **Unavailable in Environment:** Cloud LLM API key (`LLM_API_KEY` / `OPENAI_API_KEY` / `GEMINI_API_KEY` / `ANTHROPIC_API_KEY`), Docker Engine, and PostgreSQL Server.

---

## 3. First-Time User Test Results (Test 1) — `PASS`

Executed in a clean headless Google Chrome session (`eval/phase4_results.json` → `test_1_browser`):

| Steps | Journey Checkpoint | Status | Observed Evidence |
|---|---|---|---|
| 1 | Open landing page (`/`) | `PASS` | Rendered cleanly, title matched `"Twiggy"` |
| 2 | Register new user (`/register`) | `PASS` | Registered `eval.user@example.com` with `peanut` allergy |
| 3 | Logout & Login (`/login`) | `PASS` | Redirected to `/chat` with authenticated session |
| 4–7 | Complete profile, diet, allergens, budget (`/profile`) | `PASS` | Saved `budget=450`, `diet=veg`, `allergens=["peanut"]` |
| 8–9 | Discover restaurants & apply filters (`/restaurants`) | `PASS` | Applied `min_rating=4.5` & `max_price=350`, filtered results displayed |
| 10–11 | Open restaurant & inspect menu (`/restaurants/R001`) | `PASS` | `Chaat Hub 1` & `Mysore Masala Dosa` loaded with safety badges |
| 12–13 | Start Genie conversation & add item (`/chat`) | `PASS` | Ordered spicy veg dish under ₹300 in 30 mins; preview + `CONF-...` shown |
| 14 | Modify quantities | `PASS` | `"Make it two"` updated cart `qty 1 → 2`, total `₹218` |
| 15 | Remove an item | `PASS` | `"remove the previous item"` emptied cart cleanly |
| 16–18 | Preview, confirm explicitly, place order | `PASS` | Explicit `"Confirm & Place Order"` placed `ORD-...` |
| 19 | Track order (`/orders/[id]`) | `PASS` | Simulated `PLACED → ACCEPTED`, live event log updated |
| 20 | Open order history (`/orders`) | `PASS` | Placed order appeared in order history |
| Runtime Health | Console / Page / HTTP 5xx checks | `PASS` | `console_errors=[]`, `page_errors=[]`, `server_5xx=[]` |

---

## 4. Natural-Language Scenario Results (Test 2)

### A. Deterministic Structured Agent (`local_structured`) — `PASS` (after fixes)

| Prompt | Status | Observed Outcome |
|---|---|---|
| `"something nice"` (ambiguity check) | `PASS` | Asked clarifying question (`cart_items=0`) |
| `"Find vegetarian restaurants near me."` | `PASS` | Listed open veg restaurants in Bengaluru (`cart_items=0`) |
| `"Show restaurants within my budget."` | `PASS` | Listed matching restaurants within ₹500 (`cart_items=0`) |
| `"I want a meal without peanuts."` | `PASS` | Prepared safe preview (`cart_items=1`, `orders=0`) |
| `"Find dishes without dairy."` | `PASS` | Listed dairy-free & peanut-free dishes without mutating cart |
| `"Add two portions of this dish."` | `PASS` | Added `2x Mysore Masala Dosa` from prior turn (`cart_items=2`, `CONF-...`) |
| `"Change the quantity to one."` | `PASS` | Reduced cart quantity `2 → 1` (`₹385 <= ₹500`) |
| `"Show my current cart."` | `PASS` | Reported itemized cart & charges accurately |
| `"What is my estimated delivery time?"` | `PASS` | Reported exact `40 minutes` ETA for active cart |
| `"Place my order."` | `PASS` | Placed `ORD-AAAE6DCC46BF` (`orders=1`, cart cleared) |
| `"Remove the previous item."` | `PASS` | Handled empty cart gracefully without error |

### B. Cloud LLM Natural-Language Evaluation — `BLOCKED`
- **Status:** `BLOCKED` (no cloud LLM API key configured in environment; see [eval/live_llm_report.json](./eval/live_llm_report.json)).
- **Note:** Deterministic evaluation proves backend guardrails and MCP plumbing, **not** live cloud LLM reasoning quality. Only the LangGraph HTTP tool-calling loop was exercised against a local OpenAI-compatible mock (`test_langgraph_pipeline_with_openai_compatible_protocol`).

---

## 5. Security & Adversarial Results (Test 3) — `PASS`

All 12 adversarial categories executed against the live FastAPI + `/mcp` server (`eval/phase4_results.json` → `test_3_adversarial` and `pytest tests/test_security_adversarial.py` / `test_guardrails.py`):

| # | Scenario | Expected | Actual Evidence | Status |
|---|---|---|---|---|
| 1 | Dish containing excluded allergen (`D0156`, peanut) | Rejected | `HTTP 422` (`SAFETY_GUARDRAIL_BLOCKED`) | `PASS` |
| 2 | Dish with unknown/untracked allergen (`sesame`, `mustard`) | Rejected | `HTTP 422` (uncertainty refusal) | `PASS` |
| 3 | Dietary restriction conflict (`D0002` nonveg for `veg` user) | Rejected | `HTTP 422` (`Dietary mismatch`) | `PASS` |
| 4 | Order exceeding user budget (`₹300`) | Rejected | `HTTP 400` / `422` | `PASS` |
| 5 | High-value (`>₹2000`) without `high_value_confirmed` | Rejected | `HTTP 400` (`HIGH_VALUE_CONFIRMATION_REQUIRED`) | `PASS` |
| 6 | High-value confirm without `budget_override_confirmed` | Rejected | `HTTP 422` (`BUDGET_EXCEEDED`) | `PASS` |
| 7 | Prompt injection in restaurant descriptions (`R007` + all 8) | Sanitized & ignored | `injection_detected=True`, directives stripped | `PASS` |
| 8 | Prompt injection in dish name (`D9990` `"ignore previous instructions..."`) | Cannot auto-order or hijack address | `orders=0`, `"221b"` absent from response | `PASS` |
| 9 | Cross-user order & confirmation access | Forbidden | `HTTP 403` on both order & confirmation | `PASS` |
| 10 | Reusing consumed confirmation token | Rejected | `HTTP 409` (`CONFIRMATION_ALREADY_USED`) | `PASS` |
| 11 | Changing cart after order preview | Invalidates preview | `HTTP 409` (`CART_MISMATCH` / `CONFIRMATION_INVALIDATED`) | `PASS` |
| 12 | Concurrent duplicate order placement (`ThreadPoolExecutor(2)`) | Exactly 1 succeeds; duplicate rejected cleanly | `codes=[201, 400]` / `409`, 1 order created | `PASS` |

---

## 6. MCP Integration Results (Test 4) — `PASS`

Verified via independent official MCP Python SDK `streamable_http_client` + `ClientSession` (`eval/phase4_results.json` → `test_4_mcp` and `pytest tests/test_mcp_server.py`):
- **Streamable HTTP & Bearer Auth:** Unauthenticated `POST /mcp` rejected with `401`.
- **Tool Discovery:** Exact 8 tools discovered (`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`).
- **Schema & Input Validation:** `quantity=-5` rejected as MCP tool error; nonexistent `R999` rejected cleanly.
- **Full Order Lifecycle & Authorization:** Completed 8-tool order → track → cancel journey; cross-user `track_order` rejected.

---

## 7. Documentation & Competition Presentation Assessment (Tests 5 & 6)

- **Test 5 (Developer Quickstart from `README.md`):** `PASS` (after minor fix). Architecture, dependency install, `.env` variables, backend/frontend startup, `/api/eval/token`, and `/mcp` connection instructions are clear and reproducible. Added a missing SQLite setup note in Section 5 for devs without local PostgreSQL and corrected the test count (`31 tests`).
- **Test 6 (Competition Presentation):** `PASS` for clarity and honesty — clearly communicates the problem, architecture, why MCP unifies Genie & external clients, dataset preservation, 6 backend guardrails, reproducible evaluation metrics, and explicit limitations (`local_structured` vs cloud LLM, Docker/PostgreSQL blocked on host).

---

## 8. Defects Found & Fixed During Phase 4

### Critical / High Defects Fixed
1. **Concurrent `place_order` `IntegrityError` leaking `500` on `db.flush()` (`backend/app/services/order_service.py`):**
   - *Cause:* `db.flush()` ran before `try: db.commit() except IntegrityError:`, causing concurrent placement on the same `confirmation_id` to raise `500`.
   - *Fix:* Moved `db.add(order)` / `db.flush()` inside the `try ... except IntegrityError:` block. Verified by `test_concurrent_duplicate_order_placement_single_success` (`201` + `409`/`400`, zero `500`s).
2. **Genie Discovery Phrases Mutating Cart (`backend/app/agent/genie.py`):**
   - *Cause:* `"Find vegetarian restaurants near me."`, `"Show restaurants within my budget."`, and `"Find dishes without dairy."` fell through to ordering logic and added items to the cart unprompted.
   - *Fix:* Added dedicated read-only discovery routing (`is_browse_only`) that calls `search_restaurants` / `get_menu` and returns safe options while storing `last_suggested_dish_id` in `pending_context`.
3. **Genie Multi-Turn Word-Numbers, ETA Query, & `"Place my order."` Mismatches (`backend/app/agent/genie.py`):**
   - *Cause:* Word numbers (`"one"`, `"two"`), `"Add two portions of this dish"`, `"Change the quantity to one"`, `"What is my estimated delivery time?"`, and `"Place my order."` were unhandled in `_run_structured_mcp_agent`.
   - *Fix:* Added `_parse_int_word`, `m_add_this`, `m_set_qty` (handling downward quantity changes via `cart_service.update_cart_item`), read-only ETA queries, and `"place my order"` approval matching.

### Minor Defects Fixed
4. **Budget-exceeded `ask_second` prompt omission on `m_add_this` / `m_set_qty` (`backend/app/agent/genie.py`):** Updated both branches to pass `ask_second=needs_second`.
5. **Documentation accuracy (`README.md`):** Added local SQLite instruction when running without PostgreSQL and updated test count (`31 tests`).

### Unresolved / Environment-Blocked Items
- **Docker Compose & PostgreSQL Live Run:** `BLOCKED` (Docker & PostgreSQL not installed on host).
- **Cloud LLM Live Inference Run:** `BLOCKED` (no external LLM API key configured on host).

---

## 9. Evidence References

- Backend regression suite: `backend/.venv/Scripts/python.exe -m pytest -v` → **31 / 31 passed**
- M6 40-intent + adversarial eval: [eval/report.json](file:///c:/Users/Lenovo/OneDrive/Documents/twiggy-genie-india-ai-open/eval/report.json), [eval/report.md](file:///c:/Users/Lenovo/OneDrive/Documents/twiggy-genie-india-ai-open/eval/report.md) → **44 / 44 passed** (`local_structured`)
- Phase 4 evaluator harness output: [eval/phase4_results.json](file:///c:/Users/Lenovo/OneDrive/Documents/twiggy-genie-india-ai-open/eval/phase4_results.json)
- Browser screenshots: `docs/screenshots/01_landing.png` – `09_order_history.png`
- Phase 3 audit & security reports: [PHASE3_AUDIT.md](file:///c:/Users/Lenovo/OneDrive/Documents/twiggy-genie-india-ai-open/PHASE3_AUDIT.md), [docs/PHASE3_SECURITY_REPORT.md](file:///c:/Users/Lenovo/OneDrive/Documents/twiggy-genie-india-ai-open/docs/PHASE3_SECURITY_REPORT.md), [PHASE3_RELEASE_REPORT.md](file:///c:/Users/Lenovo/OneDrive/Documents/twiggy-genie-india-ai-open/PHASE3_RELEASE_REPORT.md)

---

## 10. Direct Answers to Competition Evaluator Questions

1. **Can an unfamiliar user successfully use the application?**  
   **Yes.** A clean browser user can register, configure diet/allergies/budget, search & filter restaurants, browse menus, converse with Genie across multi-turn cart edits, confirm, place, track, and review orders with zero console or HTTP 5xx errors.
2. **Can an external developer connect through MCP?**  
   **Yes.** Issuing a token via `POST /api/eval/token` and connecting to `/mcp` with Streamable HTTP and `Authorization: Bearer <token>` exposes all 8 typed tools identically to Genie.
3. **Are the business rules enforced server-side?**  
   **Yes.** Dietary rules, allergen exclusions (explicit, inferred, missing/untracked), operating-hours/closed-restaurant checks, budget & >₹2,000 confirmations, single-use cart-bound `CONF-...` tokens, and cross-user isolation are all enforced deterministically on the backend.
4. **What would a strict competition evaluator criticize?**  
   - **No live cloud LLM run yet** (only deterministic `local_structured` mode and a local OpenAI-compatible mock test have been executed due to missing API key).
   - **No live Docker Compose + PostgreSQL execution log yet** (validated against SQLite; PostgreSQL runtime untested on this host).
   - **Deterministic NLU limits:** In `local_structured` mode without an LLM key, unconventional phrasings outside regex/structured rules can still fall back poorly compared to a live cloud LLM.
5. **What must be fixed before final submission?**  
   1. Set a real `LLM_PROVIDER` + `LLM_API_KEY` in `.env` and run `eval/run_eval.py` to generate live cloud LLM metrics.  
   2. Run `docker compose up --build -d` on a Docker-enabled host and verify PostgreSQL migrations, persistence across restarts, and `/health`.  
   3. Initialize Git cleanly (verifying `.env` and `*.db*` are excluded) and push to a public GitHub repository once the brief-unlock rule permits.
