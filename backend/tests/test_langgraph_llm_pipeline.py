import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import httpx
from app.agent.genie import _json_schema_to_python_type
from app.config import get_settings


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_json_schema_nullable_type_resolution():
    # Regression test for Pydantic v2 anyOf nullable schemas in MCP tools
    assert _json_schema_to_python_type({"anyOf": [{"type": "integer"}, {"type": "null"}]}) is int
    assert _json_schema_to_python_type({"anyOf": [{"type": "number"}, {"type": "null"}]}) is float
    assert _json_schema_to_python_type({"anyOf": [{"type": "boolean"}, {"type": "null"}]}) is bool
    assert _json_schema_to_python_type({"type": "array"}) == list[str]


def test_langgraph_pipeline_with_openai_compatible_protocol(app_client, monkeypatch):
    """
    Verifies the full LangGraph StateGraph + StructuredTool + MCP Streamable HTTP loop
    end-to-end against a deterministic local OpenAI-compatible HTTP server,
    proving real tool schema generation, optional integer args (max_price),
    <untrusted_catalog_data> wrapping, and confirmation state synchronization.
    """
    turn_counter = {"n": 0}
    captured_tool_payloads: list[str] = []

    class MockOpenAIHandler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            return

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            turn_counter["n"] += 1
            msgs = body.get("messages", [])
            for m in msgs:
                if m.get("role") == "tool":
                    captured_tool_payloads.append(str(m.get("content", "")))

            step = turn_counter["n"]
            if step == 1:
                # Call search_restaurants with integer max_price (would fail if schema defaulted to str)
                choice = {
                    "index": 0,
                    "finish_reason": "tool_calls",
                    "message": {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [
                            {
                                "id": "call_1",
                                "type": "function",
                                "function": {
                                    "name": "search_restaurants",
                                    "arguments": json.dumps({"city": "Bengaluru", "max_price": 350, "limit": 3}),
                                },
                            }
                        ],
                    },
                }
            elif step == 2:
                choice = {
                    "index": 0,
                    "finish_reason": "tool_calls",
                    "message": {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [
                            {
                                "id": "call_2",
                                "type": "function",
                                "function": {
                                    "name": "add_to_cart",
                                    "arguments": json.dumps({"dish_id": "D0001", "quantity": 1}),
                                },
                            }
                        ],
                    },
                }
            elif step == 3:
                choice = {
                    "index": 0,
                    "finish_reason": "tool_calls",
                    "message": {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [
                            {
                                "id": "call_3",
                                "type": "function",
                                "function": {
                                    "name": "preview_order",
                                    "arguments": json.dumps({}),
                                },
                            }
                        ],
                    },
                }
            else:
                choice = {
                    "index": 0,
                    "finish_reason": "stop",
                    "message": {
                        "role": "assistant",
                        "content": "Preview is ready! Reply 'yes' to confirm and place your order.",
                    },
                }

            resp = {
                "id": f"chatcmpl-test-{step}",
                "object": "chat.completion",
                "created": int(time.time()),
                "model": "gpt-4o-mini",
                "choices": [choice],
                "usage": {"prompt_tokens": 100, "completion_tokens": 30, "total_tokens": 130},
            }
            raw = json.dumps(resp).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    port = _free_port()
    srv = HTTPServer(("127.0.0.1", port), MockOpenAIHandler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()

    try:
        monkeypatch.setenv("LLM_PROVIDER", "openai_compatible")
        monkeypatch.setenv("LLM_API_KEY", "test-mock-key-only")
        monkeypatch.setenv("LLM_BASE_URL", f"http://127.0.0.1:{port}/v1")
        monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
        get_settings.cache_clear()

        tok = app_client.post(
            "/api/eval/token",
            json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500},
        ).json()["token"]
        headers = {"Authorization": f"Bearer {tok}"}

        res = app_client.post(
            "/api/chat/message",
            headers=headers,
            json={"message": "Find me a veg dish in Bengaluru under 350"},
        )
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["usage"]["llm_provider"] == "openai_compatible"
        assert data["usage"]["tool_calls"] == 3
        assert data["usage"]["total_tokens"] > 0
        assert data["pending_confirmation_id"] is not None
        assert data["pending_confirmation_id"].startswith("CONF-")
        assert any("<untrusted_catalog_data>" in p for p in captured_tool_payloads)
    finally:
        srv.shutdown()
        get_settings.cache_clear()
