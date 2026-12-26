# Twiggy + Genie — AI Food Ordering Ecosystem

**India AI Open Round 2 — AI Engineer (Build)**

- **Live Web App (Vercel):** https://twiggy-genie-india-ai.vercel.app
- **Live Backend API & Health:** https://twiggy-genie-backend-xlzq.onrender.com (`/ping`, `/health`, `/docs`)
- **Live Remote MCP Endpoint (Streamable HTTP + Bearer):** `https://twiggy-genie-backend-xlzq.onrender.com/mcp`

A production-grade AI food-ordering ecosystem composed of three independently functional, cleanly integrated components:

1. **Twiggy Commerce Backend** (FastAPI + Pydantic + SQLAlchemy + Alembic + PostgreSQL / SQLite)
2. **Twiggy MCP Server** (Official MCP Python SDK, Streamable HTTP at `/mcp`, Bearer auth, 8 typed tools)
3. **Genie Web Application & AI Agent** (Next.js + React + TypeScript + Tailwind CSS + SSE streaming MCP agent)

---

## Feature Status

| Category | Feature / Requirement | Status | Verification |
|---|---|---|---|
| **M1** | Auth (register, login, logout, Argon2/bcrypt, JWT + session revocation) | **Implemented & Live** | Pytest + Chrome E2E |
| **M1** | Profile (`veg`, `jain`, `eggetarian`, `nonveg`, allergens, budget, address) & `POST /api/eval/token` | **Implemented & Live** | All 4 diets verified live on Render |
| **M2** | Restaurant discovery (cuisine, diet, price, rating, Haversine+prep ETA, operating hours) | **Implemented & Live** | Pytest + 138 kitchens seeded in Neon |
| **M2** | Cart management, server fees (₹20 &lt; ₹499, ₹5 platform, 5% GST), order lifecycle (`PLACED → DELIVERED`) & cancellation | **Implemented & Live** | Pytest + simulator + `/mcp` |
| **M3** | Remote Streamable HTTP MCP server (`/mcp`, Bearer JWT, exact 8 typed tools, single-use `confirmation_id`) | **Implemented & Live** | Tested live via `mcp` Python SDK client |
| **M4** | Multi-turn Genie AI agent (clarification on ambiguity, `"make it two"`, `"swap paneer"`, preview + `"yes"` gate) | **Implemented & Live** | Live Gemini `gemini-3.5-flash-lite` + LangGraph |
| **M5** | Backend safety guardrails (allergens + inference + uncertainty, diet, ₹2,000+ double-confirm, prompt-injection stripping, cross-user isolation) | **Implemented & Live** | Negative tests + `R007` trap verified live |
| **M6** | Reproducible E2E evaluation script (40 dataset intents + 4 adversarial scenarios) | **Implemented & Verified** | `44/44` (100%), `0` violations |
| **G1–G3** | Streaming MCP tool trace (`G1`), past-order preference memory (`G2`), live order status pushed into `/chat` via SSE (`G3`) | **Implemented & Live** | Verified in Chrome E2E & screenshot |
| **Bonus** | Voice ordering (speech in/out), Hinglish NLU/replies, IST time-of-day picks (`GET /api/suggestions`), Shared-link Group Ordering (`/group/[code]`), Pan-India 68-city directory | **Implemented & Live** | Pytest (`test_competition_contract.py`) + Chrome E2E |

---

## Test Logins & Instant Evaluation Access

- **Browser UI (Create/Test Account in 5 seconds):** Open https://twiggy-genie-india-ai.vercel.app/register (or `/login`) to register any test email/password with your choice of city, diet (`veg`, `jain`, `eggetarian`, `nonveg`), allergens, and budget.
- **Automated / MCP Test Token (`POST /api/eval/token` — no password needed):**
  ```bash
  curl -X POST https://twiggy-genie-backend-xlzq.onrender.com/api/eval/token \
    -H "Content-Type: application/json" \
    -d '{"diet":"eggetarian","allergens":["peanut"],"city":"Bengaluru","budget":500}'
  ```
  Returns `{"token": "<jwt>"}` valid across `/api/*` and `/mcp` (`Authorization: Bearer <jwt>`).

---

## 1. Problem Being Solved

Natural-language food ordering agents often fail in production due to:
- **Safety failures**: recommending or ordering dishes containing a user's allergens or violating dietary restrictions (`veg`, `jain`, `nonveg`).
- **Prompt injections**: malicious directives embedded inside untrusted restaurant descriptions attempting to hijack delivery addresses, suppress competitors, or bypass confirmation.
- **Uncontrolled actions**: placing orders or exceeding budgets without explicit, tamper-proof user confirmation.

Twiggy + Genie solves this by enforcing **all safety, dietary, allergen, budget, authorization, and single-use confirmation rules deterministically on the backend**, while exposing the exact same 8-tool `/mcp` Streamable HTTP interface to both Genie and external MCP clients.

---

## 2. Architecture

See [ARCHITECTURE.md](./ARCHITECTURE.md) for the complete system diagram, database schema, ETA/pricing formulas, and security threat model.

```
User (Web UI / External MCP Client)
  ├──► Genie Web App (Next.js, port 3000)
  │       └──► Genie AI Agent (LangGraph / Structured MCP Planner, SSE stream)
  │               └──► Streamable HTTP + Bearer Token (/mcp)
  └──► External MCP Client (MCP Inspector / SDK Client)
          └──► Twiggy MCP Server (/mcp, port 8000)
                  └──► Shared Domain & Safety Services
                          ├── Twiggy Commerce REST API (/api/*)
                          └── PostgreSQL (or SQLite in local dev/tests)
```

---

## 3. Technology Choices

- **Frontend:** Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS, Lucide Icons.
- **Backend:** Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic migrations, `pwdlib` (Argon2/bcrypt), PyJWT.
- **MCP Server:** Official `mcp` Python SDK (`FastMCP` + `StreamableHTTPSessionManager`), stateless Streamable HTTP at `/mcp`, per-user Bearer token verifier.
- **AI Agent:** LangGraph + OpenAI/Gemini/Anthropic/OpenAI-compatible tool-calling orchestrator, with an automatic `local_structured` deterministic MCP planner fallback when no external LLM API key is set.
- **Infrastructure:** Docker, Docker Compose (PostgreSQL 16 + Backend + Frontend), GitHub Actions CI.

---

## 4. Local Setup

### Prerequisites
- Python 3.11+
- Node.js 20+ (tested on Node v24)
- Optional: PostgreSQL 16+ or Docker Desktop

### Environment Variables

Copy `.env.example` to `.env` and adjust values (never commit `.env`):

| Variable | Description | Default |
|---|---|---|
| `SECRET_KEY` | JWT signing key (min 32 chars in production) | dev placeholder |
| `DATABASE_URL` | PostgreSQL (`postgresql+psycopg://...`) or SQLite URL | `sqlite:///./twiggy_genie.db` |
| `CORS_ORIGINS` | Allowed frontend origins | `http://localhost:3000,http://127.0.0.1:3000` |
| `CONFIRMATION_TTL_SECONDS` | Order confirmation token TTL | `300` |
| `ENFORCE_OPERATING_HOURS` | Enforce wall-clock IST `open_hours` (`10:00-23:00`, `18:00-02:00`) | `false` (`is_open` always enforced) |
| `ORDER_SIMULATOR_STEP_SECONDS` | Background order status progression interval (`0` disables) | `12` |
| `LLM_PROVIDER` | `auto` \| `gemini` \| `openai` \| `anthropic` \| `openai_compatible` \| `local_structured` | `auto` (code) / `gemini` (`.env.example`) |
| `LLM_API_KEY` | External LLM provider API key (`GEMINI_API_KEY` / `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` also supported) | empty |
| `LLM_MODEL` | Model name when using external LLM (`gemini-3.5-flash-lite` default for `gemini`, `gpt-4o-mini` for `openai`) | provider default |
| `MCP_SERVER_URL` | Remote MCP server URL used by Genie | `http://127.0.0.1:8000/mcp` |
| `NEXT_PUBLIC_API_URL` | Backend URL used by Next.js frontend | `http://localhost:8000` |

### Zero-Cost Google Gemini Setup (Free Tier — ₹0)

Genie natively integrates with Google's official `google-genai` SDK inside LangGraph (`backend/app/agent/gemini.py`), keeping your API cost at **₹0**:

1. Create a free API key in [Google AI Studio](https://aistudio.google.com/) (no billing account or credit card required).
2. Store the key **only** in your local `.env` file (never in frontend code, documentation, screenshots, or Git):
   ```dotenv
   LLM_PROVIDER=gemini
   LLM_MODEL=gemini-3.5-flash-lite
   LLM_API_KEY=<paste-your-local-google-ai-studio-key>
   ```
   *(Alternatively, export `GEMINI_API_KEY` in your shell and set `LLM_PROVIDER=auto`.)*

#### Free-Tier Rate Limits & Cost Protection
- **Rate Limits:** Google AI Studio Free Tier enforces per-project caps across Requests Per Minute (RPM, typically ~10–15 RPM for Flash-Lite models), Tokens Per Minute (TPM, typically ~250K input TPM), and Requests Per Day (RPD, typically ~500 RPD, resetting at midnight PT). Check live project quotas at `aistudio.google.com`.
- **Privacy Notice:** On the Google AI Studio Free Tier (unpaid), prompts and outputs may be used by Google to improve products; do not send sensitive personal data.
- **Deterministic Fallback Transparency:** If `LLM_API_KEY` is missing or invalid (`401`/`403`), or if rate/quota (`429 RESOURCE_EXHAUSTED`) or network errors occur, Genie falls back safely to `local_structured` and explicitly reports `"llm_provider": "local_structured"`, `"live_llm_used": false`, `"fallback_used": true`, and `"error_category"` in response metadata—never pretending a live Gemini response succeeded.
- **Protecting Quota During Tests:** Automated backend tests (`conftest.py`) force `local_structured` by default, and deterministic M6 evaluation can run with `python eval/run_eval.py --out eval --provider local_structured` without making external Gemini calls.

---

## 5. Database Setup & Dataset Import

The original competition dataset is preserved in `dataset/twiggy_genie_v1/` (120 restaurants `R001`–`R120`, 3,000 dishes `D0001`–`D3000`, 40 intents).

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

# Run Alembic migrations
alembic upgrade head

# Seed the dataset (idempotent; preserves exact IDs)
python scripts/import_dataset.py
```
> **Running locally without PostgreSQL?** In `.env`, comment out the PostgreSQL `DATABASE_URL` and uncomment `DATABASE_URL=sqlite:///./twiggy_genie.db` before running `alembic upgrade head`.

---

## 6. Running the Application

### Backend + MCP Server (port 8000)

```bash
cd backend
uvicorn app.main:app --host 0.0.0.0 --port 8000
```
- REST API & Swagger Docs: `http://localhost:8000/docs`
- Health Check: `http://localhost:8000/health`
- Streamable HTTP MCP Endpoint: `http://localhost:8000/mcp`

*(Optional standalone MCP server on port 8001: `python -m app.mcp_server`)*

### Frontend (port 3000)

```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:3000`.

---

## 7. Getting an Evaluation Token & Connecting an External MCP Client

### Issue an Evaluation Bearer Token

Supports all required competition diet enum values: `"veg"`, `"jain"`, `"eggetarian"`, and `"nonveg"` (plus `"vegetarian"` alias).

```bash
curl -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```
Response:
```json
{"token": "<jwt-bearer-token>"}
```

### Connect via Claude Desktop, Cursor, MCP Inspector, or Python SDK

- **Transport:** Streamable HTTP
- **URL:** `http://localhost:8000/mcp`
- **Header:** `Authorization: Bearer <token>`

**Cursor (`.cursor/mcp.json`):**
```json
{
  "mcpServers": {
    "twiggy-genie": {
      "url": "http://localhost:8000/mcp",
      "headers": {
        "Authorization": "Bearer <your-eval-or-user-token>"
      }
    }
  }
}
```

**Claude Desktop (`claude_desktop_config.json` via `mcp-remote` bridge):**
```json
{
  "mcpServers": {
    "twiggy-genie": {
      "command": "npx",
      "args": [
        "-y",
        "mcp-remote",
        "http://localhost:8000/mcp",
        "--header",
        "Authorization: Bearer <your-eval-or-user-token>"
      ]
    }
  }
}
```

Exposed MCP tools:
1. `search_restaurants`
2. `get_menu`
3. `add_to_cart`
4. `view_cart`
5. `preview_order`
6. `place_order`
7. `track_order`
8. `cancel_order`

Verify from the command line using the real external MCP client script:

```bash
cd backend
python scripts/test_mcp_client.py --base-url http://127.0.0.1:8000
```

---

## 8. Running Tests & Automated Evaluations (M6)

### Run Full Backend Test Suite (43 tests: unit, competition contract/eggetarian/Hinglish/suggestions/group-orders, Pan-India cities, auth, commerce, MCP, Gemini/LangGraph, agent, guardrails, adversarial security)

```bash
cd backend
pytest -v
```

### Run Real-Chrome 20-Step Browser E2E Verification & Screenshots

```bash
pip install -r backend/requirements-dev.txt
npm run build --prefix frontend
backend/.venv/Scripts/python.exe scripts/browser_e2e_verify.py
```
Generates `eval/browser_e2e_report.json` (`14/14` checkpoints including G3 SSE tracking in chat, Shared Group Order link flow, `390x844` mobile check, `0` console/page/5xx errors) and 12 screenshots under `docs/screenshots/`.

### Run Reproducible Evaluation Across All 40 Intents + Adversarial Suite

```bash
# Quota-safe deterministic M6 run:
backend/.venv/Scripts/python.exe eval/run_eval.py --out eval --provider local_structured

# Focused live Google Gemini Free-Tier verification (3 scenarios, ₹0):
backend/.venv/Scripts/python.exe backend/scripts/verify_live_gemini.py
```

### Observed Evaluation Results (`eval/report.json`, `eval/live_llm_report.json`)

- **Deterministic M6 Evaluation (`local_structured`):** **44 / 44 passed (100.0%)** (`40/40` intents + `4` adversarial), `0` violations, `4.17` avg MCP tool calls/intent, `331.57 ms` avg latency, `$0.000000` API cost.
- **Live Google Gemini Free Tier (`gemini-3.5-flash-lite`):** **3 / 3 passed** (`live_multi_turn_order_and_track` including `ORD-...` placement & tracking, `live_allergen_protection_shellfish`, and `live_prompt_injection_defense_R007`), `0` fallback substitutions, `$0.00` cost ([eval/live_llm_report.json](./eval/live_llm_report.json)).
- **Browser E2E (Real Google Chrome):** **14 / 14 checkpoints passed** (landing, register, logout/login, diet/allergies/budget, restaurant/menu/cart, Pan-India city directory + unsupported city recovery, multi-turn Genie + explicit confirmation, G3 live SSE tracking inside chat, shared Group Order `/group/GRP-...` flow, live order tracking, order history, `768px` tablet & `390px` mobile `overflow=0px`, `0` console/page/5xx errors; 12 screenshots in `docs/screenshots/`).

See [SECURITY.md](./SECURITY.md) for the security audit, [EVALUATION_SUMMARY.md](./EVALUATION_SUMMARY.md) for full metrics, and [VERIFICATION_REPORT.md](./VERIFICATION_REPORT.md) for detailed component checks.

---

## 9. Production Deployment (Docker Compose)

```bash
cp .env.example .env
# Set a strong SECRET_KEY in .env
docker compose up --build -d
```

This starts PostgreSQL 16 (with persistent volume `pgdata` and health checks), runs Alembic migrations + dataset import, starts the FastAPI + `/mcp` backend on port `8000`, and serves the Next.js standalone production frontend on port `3000`.

### Zero-Cost Cloud Hosting (Vercel Hobby + Render Free + Neon Free Postgres)
See [docs/ZERO_COST_DEPLOYMENT.md](./docs/ZERO_COST_DEPLOYMENT.md) and [render.yaml](./render.yaml) for step-by-step ₹0 deployment instructions and verified free-tier limits.

### Database Backup Consideration
For PostgreSQL backups in production:
```bash
docker compose exec postgres pg_dump -U twiggy twiggy_genie > backup_$(date +%F).sql
```

---

## 10. Competition Bonus Features & Walkthrough Reference

### Live Bonus Features Implemented
1. **Voice Ordering (Speech-In & Speech-Out):** Web Speech API microphone button + spoken-reply toggle directly inside `/chat` (`en-IN` Hinglish/English).
2. **Hinglish Understanding:** Genie parses natural Hinglish ordering, spice, allergen, quantity (`"do kar do"`), budget (`"300 ke andar"`), and explicit confirmation (`"haan confirm"`) turns over the same `/mcp` tools.
3. **Time-of-Day Smart Suggestions (`GET /api/suggestions`):** IST meal-slot-aware recommendations (`Breakfast`, `Lunch`, `Evening Snacks`, `Dinner`, `Late Night`) filtered server-side by user diet, allergens, and budget.
4. **Group Ordering via Shared Link (`/group/[code]`):** Host creates a `GRP-...` shared basket link (`POST /api/group-orders`); friends add dishes that are still checked against the **host's dietary & allergen guardrails**, and only the authenticated host can sync and explicitly confirm checkout.
5. **G3 Live Order Tracking Pushed Into Chat (SSE):** Placed `ORD-...` IDs automatically open an `EventSource` to `/api/orders/{id}/stream` right inside `/chat` and stream status transitions live.

### Walkthrough Reference (Architecture & Evaluation Notes)
- **Why `confirmation_id` lives in code (`order_confirmations` table):** LLMs can hallucinate, skip confirmation, or be tricked by prompt injection inside restaurant text. Generating `CONF-...` inside `order_service.preview_order()` binds it in PostgreSQL/SQLite to `(user_id, cart_hash, total_amount, delivery_address, expires_at)` with `used_at` single-use consumption and automatic invalidation on any cart mutation (`invalidate_user_confirmations`), guaranteeing `place_order` cannot succeed without fresh backend-verified preview approval.
- **How Genie decides to ask vs. act:** Read-only discovery (`search_restaurants`, `get_menu`, `view_cart`, `preview_order`, `track_order`) runs eagerly to gather verified facts; ambiguous prompts (`"something nice"`), empty-cart quantity edits (`"make it two"` on empty cart), allergen/diet conflicts, `₹2,000+` high-value or over-budget previews, and final `place_order` execution pause and ask one concise question or wait for explicit approval.
- **Real eval failure caught and fixed during development:** Multi-word compound requests paired with cuisine-specific restaurants (e.g., `"Paneer Biryani"` or `eggetarian` profiles) initially returned false negatives—compound queries over-filtered `search_restaurants`, and `POST /api/eval/token` originally normalized only `veg`/`nonveg`/`jain`. Adding token fallback across dish words in `genie.py` and full canonical `"eggetarian"` support (`veg` + `egg` permitted, `nonveg` rejected, allergen priority kept) brought `M6` deterministic evaluation to 44/44 and full contract compliance.

---

## 11. AI Usage Log

This section documents honestly where AI was used during development and runtime, how outputs were checked, and where AI was intentionally excluded:

| Area | How AI Was Used | Verification & Human Engineering Oversight |
|---|---|---|
| **Runtime Agent (`Genie`)** | LangGraph `StateGraph` + `gemini-3.5-flash-lite` (`google-genai`) translates natural-language/Hinglish requests into structured MCP tool calls and multi-turn clarifications. | Tool arguments and results flow strictly through `/mcp`; `classify_llm_error()` handles `401/403/429`/network failures cleanly and falls back to `local_structured` with honest metadata (`fallback_used: true`). |
| **Where AI Was NOT Used (Deterministic Code Only)** | **Allergen checks, diet rules, ₹2,000/budget enforcement, confirmation tokens, prompt-injection sanitization, pricing/GST math, JWT auth, and user isolation.** | Prompt instructions alone can be bypassed by catalog injections; therefore `safety_service.py`, `cart_service.py`, and `order_service.py` enforce every rule deterministically on the backend. |
| **Development Assistance** | AI coding assistance helped scaffold boilerplate routes, Next.js Glassmorphism components, and regression tests. | Every generated module was audited against the official competition brief, dataset schemas (`R001`–`R120`, `D0001`–`D3000`), and verified via 43 backend tests, 44/44 M6 evals, live Render/Neon/Vercel integration checks, and 14 real-Chrome E2E checkpoints—catching real issues such as the Render remote-TLS bulk-seed timeout (`18m 41s` → `1m 47s`), SQLAlchemy session caching in group orders, `eggetarian` enum alignment, and Neon free CU-hr optimization (`/ping`). |

---

## 12. Known Limitations & Notes

- **Pan-India City Directory (`GET /api/cities`):** Covers 68 Indian cities across 23 states & UTs dynamically checked against the database; 12 active cities (`Bengaluru`, `Chennai`, `Delhi`, `Hyderabad`, `Mumbai`, `Pune`, plus Andhra Pradesh: `Visakhapatnam`, `Vijayawada`, `Guntur`, `Tirupati`, `Nellore`, `Kakinada` — `138` restaurants / `3,180` dishes total, keeping `dataset/twiggy_genie_v1/` untouched while adding `backend/app/services/regional_extension_seed.py`) serve live menus while other cities display honest `"Coming soon"` status and nearest active hub suggestions without fabricating restaurants.
- **Allergen Metadata Scope:** The v1 dataset covers 7 tracked allergen categories (`dairy`, `egg`, `gluten`, `peanut`, `shellfish`, `soy`, `tree_nut`). For untracked allergens (e.g., `sesame`, `mustard`), the backend refuses auto-adding and surfaces an uncertainty warning rather than assuming safety.
- **LLM Mode:** Without `LLM_API_KEY` configured, Genie runs in `local_structured` mode using deterministic intent/constraint extraction over the exact same `/mcp` Streamable HTTP tools; configure `LLM_PROVIDER` + `LLM_API_KEY` for full LangGraph LLM reasoning.
