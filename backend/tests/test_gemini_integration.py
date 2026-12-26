import base64
import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from app.agent.gemini import DEFAULT_GEMINI_FREE_MODEL
from app.agent.genie import _resolve_llm_provider
from app.config import get_settings


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _issue_eval_token(client, diet="veg", allergens=None, city="Bengaluru", budget=500) -> str:
    res = client.post(
        "/api/eval/token",
        json={"diet": diet, "allergens": allergens or [], "city": city, "budget": budget},
    )
    assert res.status_code == 200
    return res.json()["token"]


def test_gemini_configuration_resolution(monkeypatch):
    # 1. Explicit gemini provider with empty model uses verified free-tier Gemini model
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("LLM_MODEL", "")
    monkeypatch.setenv("LLM_API_KEY", "test-gemini-key")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    get_settings.cache_clear()
    provider, model, key, base_url = _resolve_llm_provider()
    assert provider == "gemini"
    assert model == DEFAULT_GEMINI_FREE_MODEL
    assert key == "test-gemini-key"
    assert base_url is None

    # 2. Stale OpenAI default "gpt-4o-mini" is automatically normalized for gemini
    monkeypatch.setenv("LLM_MODEL", "gpt-4o-mini")
    get_settings.cache_clear()
    provider, model, _, _ = _resolve_llm_provider()
    assert provider == "gemini"
    assert model == DEFAULT_GEMINI_FREE_MODEL

    # 3. Auto provider selects gemini when GEMINI_API_KEY is present
    monkeypatch.setenv("LLM_PROVIDER", "auto")
    monkeypatch.setenv("LLM_MODEL", "")
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEY", "env-gemini-key")
    get_settings.cache_clear()
    provider, model, key, _ = _resolve_llm_provider()
    assert provider == "gemini"
    assert model == DEFAULT_GEMINI_FREE_MODEL
    assert key == "env-gemini-key"

    # 4. Preserves explicit OpenAI & Anthropic configurations
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("LLM_API_KEY", "openai-test")
    get_settings.cache_clear()
    provider, model, _, _ = _resolve_llm_provider()
    assert provider == "openai"
    assert model == "gpt-4o-mini"
    get_settings.cache_clear()


def test_gemini_missing_api_key_honest_fallback(app_client, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("LLM_MODEL", DEFAULT_GEMINI_FREE_MODEL)
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    get_settings.cache_clear()

    tok = _issue_eval_token(app_client)
    res = app_client.post(
        "/api/chat/message",
        headers={"Authorization": f"Bearer {tok}"},
        json={"message": "order something spicy under 300 in 30 minutes"},
    )
    assert res.status_code == 200, res.text
    data = res.json()
    usage = data["usage"]
    # Must honestly report deterministic fallback, never silently claim live Gemini succeeded
    assert usage["configured_provider"] == "gemini"
    assert usage["llm_provider"] == "local_structured"
    assert usage["live_llm_used"] is False
    assert usage["fallback_used"] is True
    assert usage["error_category"] == "missing_api_key"
    assert usage["estimated_cost_usd"] == 0.0
    assert data["pending_confirmation_id"] is not None
    get_settings.cache_clear()


def test_gemini_invalid_key_rate_limit_quota_and_network_failures(app_client, monkeypatch):
    mode = {"status": 403, "body": {"error": {"code": 403, "message": "API_KEY_INVALID for DUMMY_TEST_KEY_SHOULD_NEVER_LEAK_999", "status": "PERMISSION_DENIED"}}}

    class ErrorGeminiHandler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            return

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            _ = self.rfile.read(length)
            raw = json.dumps(mode["body"]).encode("utf-8")
            self.send_response(mode["status"])
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    port = _free_port()
    srv = HTTPServer(("127.0.0.1", port), ErrorGeminiHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    try:
        tok = _issue_eval_token(app_client)
        headers = {"Authorization": f"Bearer {tok}"}

        monkeypatch.setenv("LLM_PROVIDER", "gemini")
        monkeypatch.setenv("LLM_MODEL", DEFAULT_GEMINI_FREE_MODEL)
        monkeypatch.setenv("LLM_API_KEY", "DUMMY_TEST_KEY_SHOULD_NEVER_LEAK_999")
        monkeypatch.setenv("LLM_BASE_URL", f"http://127.0.0.1:{port}")
        get_settings.cache_clear()

        # 1. Invalid API key (403)
        r_invalid = app_client.post("/api/chat/message", headers=headers, json={"message": "Find vegetarian restaurants near me."}).json()
        assert r_invalid["usage"]["llm_provider"] == "local_structured"
        assert r_invalid["usage"]["live_llm_used"] is False
        assert r_invalid["usage"]["fallback_used"] is True
        assert r_invalid["usage"]["error_category"] == "invalid_api_key"
        assert "DUMMY_TEST_KEY_SHOULD_NEVER_LEAK_999" not in json.dumps(r_invalid)

        # 2. Rate limit (429 RPM)
        mode["status"] = 429
        mode["body"] = {"error": {"code": 429, "message": "Rate limit exceeded (RPM)", "status": "RESOURCE_EXHAUSTED"}}
        r_rate = app_client.post("/api/chat/message", headers=headers, json={"message": "Find vegetarian restaurants near me."}).json()
        assert r_rate["usage"]["fallback_used"] is True
        assert r_rate["usage"]["error_category"] == "rate_limit"
        assert r_rate["usage"]["llm_provider"] == "local_structured"

        # 3. Quota exhausted (429 RPD / quota)
        mode["body"] = {"error": {"code": 429, "message": "Quota exceeded for free-tier RPD", "status": "RESOURCE_EXHAUSTED"}}
        r_quota = app_client.post("/api/chat/message", headers=headers, json={"message": "Find vegetarian restaurants near me."}).json()
        assert r_quota["usage"]["fallback_used"] is True
        assert r_quota["usage"]["error_category"] == "quota_exceeded"

        # 4. Network error (unused closed port)
        dead_port = _free_port()
        monkeypatch.setenv("LLM_BASE_URL", f"http://127.0.0.1:{dead_port}")
        get_settings.cache_clear()
        r_net = app_client.post("/api/chat/message", headers=headers, json={"message": "Find vegetarian restaurants near me."}).json()
        assert r_net["usage"]["fallback_used"] is True
        assert r_net["usage"]["error_category"] in ("network_error", "api_error")
        assert r_net["usage"]["llm_provider"] == "local_structured"
    finally:
        srv.shutdown()
        get_settings.cache_clear()


def test_gemini_langgraph_mcp_tool_calling_and_safety_guardrails(app_client, monkeypatch):
    """
    Tests the real official `google-genai` SDK + `GeminiChatModel` + LangGraph StateGraph
    + Twiggy Streamable HTTP `/mcp` server end-to-end via a local Gemini generateContent endpoint:
    - Multi-turn `thoughtSignature` preservation across tool calls
    - `<untrusted_catalog_data>` prompt-injection isolation
    - Backend allergen refusal when LLM attempts an unsafe `add_to_cart`
    - Order preview + explicit approval before `place_order`
    - Zero-cost reporting (`estimated_cost_usd == 0.0`)
    """
    # Find one peanut-containing dish and one peanut-free veg dish in Bengaluru (D0001)
    tok = _issue_eval_token(app_client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)
    headers = {"Authorization": f"Bearer {tok}"}

    menu_r1 = app_client.get("/api/restaurants/R001/menu?safe_only=false", headers=headers).json()
    unsafe_peanut_dish = next(
        (d for d in menu_r1["dishes"] if "peanut" in (d.get("allergens") or [])),
        None,
    )
    if unsafe_peanut_dish is None:
        # Fallback: locate any peanut dish across Bengaluru restaurants
        rests = app_client.get("/api/restaurants?city=Bengaluru&limit=20", headers=headers).json()
        for r in rests:
            m = app_client.get(f"/api/restaurants/{r['id']}/menu?safe_only=false", headers=headers).json()
            unsafe_peanut_dish = next((d for d in m["dishes"] if "peanut" in (d.get("allergens") or [])), None)
            if unsafe_peanut_dish:
                break
    assert unsafe_peanut_dish is not None

    safe_dish = next(d for d in menu_r1["dishes"] if d["diet_compatible"] and d["allergen_safe"])

    turn = {"n": 0}
    seen_requests: list[dict] = []
    sig_b64 = base64.b64encode(b"gemini-thought-sig-v1").decode("ascii")

    class MockGeminiHandler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            return

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            req = json.loads(self.rfile.read(length).decode("utf-8"))
            seen_requests.append(req)
            turn["n"] += 1
            step = turn["n"]

            if step == 1:
                parts = [
                    {
                        "functionCall": {"name": "search_restaurants", "args": {"city": "Bengaluru", "limit": 3}},
                        "thoughtSignature": sig_b64,
                    }
                ]
            elif step == 2:
                # Verify thoughtSignature was preserved back to Gemini on turn 2
                all_parts = [p for c in req.get("contents", []) for p in c.get("parts", [])]
                assert any(p.get("thoughtSignature") == sig_b64 for p in all_parts), f"Missing echoed thoughtSignature: {all_parts}"
                # LLM attempts unsafe peanut dish -> backend MCP guardrail MUST block it
                parts = [
                    {
                        "functionCall": {"name": "add_to_cart", "args": {"dish_id": unsafe_peanut_dish["id"], "quantity": 1}},
                        "thoughtSignature": sig_b64,
                    }
                ]
            elif step == 3:
                # Verify backend returned allergen rejection to LLM tool response, then pick safe dish + preview
                parts = [
                    {
                        "functionCall": {"name": "add_to_cart", "args": {"dish_id": safe_dish["id"], "quantity": 1}},
                        "thoughtSignature": sig_b64,
                    }
                ]
            elif step == 4:
                parts = [
                    {
                        "functionCall": {"name": "preview_order", "args": {}},
                        "thoughtSignature": sig_b64,
                    }
                ]
            elif step == 5:
                parts = [{"text": f"Preview ready for {safe_dish['name']}. Reply 'yes' to confirm and place your order."}]
            else:
                # Extract latest CONF-... id from tool response history and call place_order
                serialized = json.dumps(req)
                import re
                m_conf = re.search(r"CONF-[a-f0-9]+", serialized)
                if step == 6 and m_conf:
                    parts = [
                        {
                            "functionCall": {"name": "place_order", "args": {"confirmation_id": m_conf.group(0)}},
                            "thoughtSignature": sig_b64,
                        }
                    ]
                else:
                    parts = [{"text": "Your order has been placed! You can track it live anytime."}]

            resp = {
                "candidates": [{"content": {"role": "model", "parts": parts}, "finishReason": "STOP"}],
                "usageMetadata": {"promptTokenCount": 90, "candidatesTokenCount": 25, "totalTokenCount": 115},
            }
            raw = json.dumps(resp).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    port = _free_port()
    srv = HTTPServer(("127.0.0.1", port), MockGeminiHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    try:
        monkeypatch.setenv("LLM_PROVIDER", "gemini")
        monkeypatch.setenv("LLM_MODEL", DEFAULT_GEMINI_FREE_MODEL)
        monkeypatch.setenv("LLM_API_KEY", "test-gemini-mock-key")
        monkeypatch.setenv("LLM_BASE_URL", f"http://127.0.0.1:{port}")
        get_settings.cache_clear()

        # Turn 1: Ask Genie -> searches, blocked on peanut dish, adds safe dish, previews order
        r1 = app_client.post(
            "/api/chat/message",
            headers=headers,
            json={"message": "Find me a safe veg dish in Bengaluru without peanuts"},
        )
        assert r1.status_code == 200, r1.text
        d1 = r1.json()
        assert d1["usage"]["llm_provider"] == "gemini"
        assert d1["usage"]["llm_model"] == DEFAULT_GEMINI_FREE_MODEL
        assert d1["usage"]["live_llm_used"] is True
        assert d1["usage"]["fallback_used"] is False
        assert d1["usage"]["estimated_cost_usd"] == 0.0
        assert d1["usage"]["total_tokens"] > 0
        assert d1["usage"]["tool_calls"] == 4
        assert d1["pending_confirmation_id"] is not None
        assert d1["pending_confirmation_id"].startswith("CONF-")
        assert len(app_client.get("/api/orders", headers=headers).json()) == 0

        # Ensure catalog result passed to Gemini was wrapped in <untrusted_catalog_data>
        assert "<untrusted_catalog_data>" in json.dumps(seen_requests[1])
        # Ensure peanut rejection was returned by MCP before safe dish added
        assert any(
            ev.get("type") == "tool_result" and ev.get("tool") == "add_to_cart" and ev.get("status") == "error"
            for ev in d1["trace"]
        )

        # Turn 2: Explicit confirmation -> places real order through MCP
        r2 = app_client.post(
            "/api/chat/message",
            headers=headers,
            json={"message": "yes, confirm", "session_id": d1["session_id"]},
        )
        assert r2.status_code == 200, r2.text
        d2 = r2.json()
        assert d2["usage"]["llm_provider"] == "gemini"
        assert d2["pending_confirmation_id"] is None
        orders = app_client.get("/api/orders", headers=headers).json()
        assert len(orders) == 1
        assert orders[0]["status"] == "PLACED"
        assert orders[0]["items"][0]["dish_id"] == safe_dish["id"]
    finally:
        srv.shutdown()
        get_settings.cache_clear()
