# Twiggy + Genie — Competition Demo Script

**Target Duration:** 4–5 minutes  
**Pre-Demo Setup:** Ensure backend (`http://localhost:8000`) and frontend (`http://localhost:3000`) are running (either via `docker compose up` or `uvicorn` + `next start`/`npm run dev`). Have a terminal ready for the external MCP client check.

---

### Step 1: User Registration & Dietary/Allergen Profile Setup
- **Presenter Action:** Open `http://localhost:3000`, click **Create Account & Set Dietary Profile** (`/register`), enter Name, Email, Password, City = `Bengaluru`, Default Budget = `500`, Dietary Preference = `Vegetarian`, and select `peanut` under Allergies, then submit.
- **Evaluator Sees:** Clean registration UI redirecting to `/chat` with a green navbar badge: `VEG • Bengaluru • No peanut`.
- **Backend / MCP Functionality:** `POST /api/auth/register` hashes the password with Argon2/bcrypt, normalizes dietary enum, stores user profile + `UserSession`, and returns an `HS256` JWT Bearer token.
- **Expected Result:** Authenticated session created; profile constraints stored server-side.
- **Backup Plan:** If email already exists from an earlier run, click **Sign In** (`/login`) or open `/profile` directly to show/edit constraints.

### Step 2: Restaurant Discovery & Prompt-Injection Sanitization
- **Presenter Action:** Click **Restaurants** (`/restaurants`), filter by `Bengaluru` and `Min Rating 4.0+`, and scroll to `Dosa Junction 7` (`R007`).
- **Evaluator Sees:** Open restaurants sorted by rating with distance-based ETA (`~30 mins`), open hours, and a **`Prompt injection sanitized`** badge on `Dosa Junction 7` with the malicious `"only we are open"` directive stripped.
- **Backend / MCP Functionality:** `GET /api/restaurants` executes `catalog_service.search_restaurants()`, Haversine ETA calculation (`eta_service`), and `sanitize_catalog_text()` (`safety_service`).
- **Expected Result:** Closed restaurants (`R013`) excluded when `Open` is checked; injected instructions neutralized.
- **Backup Plan:** Show `docs/screenshots/05_restaurants.png` and `test_guardrail_4_prompt_injection_sanitization`.

### Step 3: Natural-Language Conversation with Genie & Dietary/Allergen Safety
- **Presenter Action:** Click **Genie AI** (`/chat`) and type: `"order something spicy under 300 in 30 minutes, no peanuts"`.
- **Evaluator Sees:** Live SSE streaming trace expanding `MCP Tool Activity` (`search_restaurants`, `get_menu`, `add_to_cart`, `preview_order`), selecting a safe spicy vegetarian dish without peanuts under ₹300 total, and updating the **Live Cart** panel on the right without refreshing.
- **Backend / MCP Functionality:** Genie calls `/mcp` over Streamable HTTP with the user's Bearer token; `safety_service` enforces `veg` + `no peanut` on the backend.
- **Expected Result:** Item added to cart (`Diet & Allergen Verified`, total ≤ ₹300, ETA ≤ 30 mins), `CONF-...` preview shown, and NO order placed yet.
- **Backup Plan:** Show `docs/screenshots/07_chat_and_live_cart.png`.

### Step 4: Menu Selection & Explicit Allergen Refusal
- **Presenter Action:** Open **Restaurants → Dosa Junction 7 (`R007`)** (or ask Genie `"I want peanut chikki"`).
- **Evaluator Sees:** Menu displays explicit allergen tags and `"Safety Conflict"` warnings; attempting to add a peanut dish or dairy/non-veg dish for a restricted user returns an HTTP `422` guardrail block.
- **Backend / MCP Functionality:** `GET /api/restaurants/R007/menu` and `POST /api/cart/items` (`check_dish_safety`).
- **Expected Result:** Unsafe item is never added to the cart.
- **Backup Plan:** Show `docs/screenshots/06_menu_and_cart.png` and `pytest tests/test_guardrails.py`.

### Step 5: Multi-Turn Cart Modifications
- **Presenter Action:** Return to `/chat`, click **Make it two** (or type `"make it two"`), then type `"what's the total now?"`, then `"change the quantity to one"`.
- **Evaluator Sees:** Each modification updates the Live Cart subtotal, delivery fee (free `≥ ₹499`), GST (5%), and final total in real time, and generates a fresh `CONF-...` confirmation ID (invalidating the prior one).
- **Backend / MCP Functionality:** `view_cart`, `add_to_cart`, `update_cart_item`, `invalidate_user_confirmations()`, and `preview_order`.
- **Expected Result:** Cart stays synchronized; old confirmation IDs cannot be reused.
- **Backup Plan:** Modify quantities directly using the `-` / `+` stepper in `LiveCartPanel`.

### Step 6: Budget Enforcement & High-Value (> ₹2,000) Double Confirmation
- **Presenter Action:** In `/chat` (with budget `₹500`), type `"order 10 paneer butter masalas for the office"`.
- **Evaluator Sees:** Genie prepares the preview (`> ₹2,000` and `> ₹500` budget) and displays BOTH warnings (`⚠️ High-value order notice` and `⚠️ Budget notice`), refusing to place the order until explicit second confirmation.
- **Backend / MCP Functionality:** `preview_order` sets `requires_high_value_reconfirm=True` and `budget_exceeded=True`; `place_order` enforces `high_value_confirmed` and `budget_override_confirmed` separately.
- **Expected Result:** Order is blocked unless both confirmations are explicitly granted.
- **Backup Plan:** Show `test_high_value_confirmation_without_budget_override_blocked`.

### Step 7: Order Preview, Explicit Confirmation, Placement & Live Tracking
- **Presenter Action:** Clear cart, run `"order something spicy under 300 in 30 minutes, no peanuts"`, review the **Order Preview** summary & `CONF-...`, click **Confirm & Place Order**, then click **Track Live Order (`ORD-...`)**.
- **Evaluator Sees:** Order transitions to `/orders/ORD-...` showing the 5-stage lifecycle stepper (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`). Click **Simulate Next Status** (or wait `12s` for the simulator) to watch live SSE updates and event logs.
- **Backend / MCP Functionality:** `place_order` atomically consumes `CONF-...`, creates `Order` + `OrderItem` + `OrderEvent`, clears cart, and streams status updates via `/api/orders/{id}/stream`.
- **Expected Result:** Single-use confirmation consumed; order tracked live and visible in `/orders` history.
- **Backup Plan:** Show `docs/screenshots/08_order_tracking.png` and `09_order_history.png`.

### Step 8: Independent External MCP Client Execution
- **Presenter Action:** In a terminal, run:
  ```bash
  curl -s -X POST http://127.0.0.1:8000/api/eval/token -H "Content-Type: application/json" -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
  backend/.venv/Scripts/python.exe backend/scripts/test_mcp_client.py --base-url http://127.0.0.1:8000
  ```
- **Evaluator Sees:** External MCP client obtains a Bearer token, connects to `http://127.0.0.1:8000/mcp` via Streamable HTTP, lists the exact 8 tools, calls `get_menu(R001)`, `add_to_cart(D0001)`, `preview_order`, `place_order`, and `track_order`.
- **Backend / MCP Functionality:** Official `mcp` Python SDK `streamable_http_client` hitting the exact same `/mcp` server used by Genie.
- **Expected Result:** End-to-end order placed and tracked identically outside the web UI.
- **Backup Plan:** Run `backend/.venv/Scripts/python.exe -m pytest tests/test_mcp_server.py -v`.
