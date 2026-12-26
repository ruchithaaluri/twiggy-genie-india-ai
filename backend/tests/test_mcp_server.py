import json
import socket
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from app import database
from app.services.dataset_importer import import_dataset


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture()
def live_mcp_server(tmp_path: Path, monkeypatch):
    db_path = tmp_path / "mcp_live.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("ORDER_SIMULATOR_STEP_SECONDS", "0")
    monkeypatch.setenv("ENFORCE_OPERATING_HOURS", "false")

    database.configure_database(db_url)
    database.Base.metadata.create_all(bind=database.engine)
    db = database.SessionLocal()
    try:
        import_dataset(db)
    finally:
        db.close()

    from app.main import create_app

    app = create_app(start_background_tasks=False)
    port = _find_free_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    base_url = f"http://127.0.0.1:{port}"
    deadline = time.time() + 15.0
    with httpx.Client(trust_env=False) as probe:
        while time.time() < deadline:
            try:
                r = probe.get(f"{base_url}/health", timeout=1.0)
                if r.status_code == 200:
                    break
            except Exception:
                time.sleep(0.1)
        else:
            server.should_exit = True
            raise RuntimeError("Live MCP test server failed to start.")

    yield base_url

    server.should_exit = True
    thread.join(timeout=5)
    database.engine.dispose()


def _parse_tool_result(res) -> dict:
    if getattr(res, "structuredContent", None):
        return res.structuredContent
    text = "".join(getattr(c, "text", "") for c in res.content)
    return json.loads(text)


@pytest.mark.asyncio
async def test_mcp_rejects_unauthenticated_requests(live_mcp_server: str):
    async with httpx.AsyncClient(trust_env=False) as client:
        r1 = await client.post(f"{live_mcp_server}/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert r1.status_code == 401
        r2 = await client.post(
            f"{live_mcp_server}/mcp",
            headers={"Authorization": "Bearer invalid.jwt.token"},
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        )
        assert r2.status_code == 401


@pytest.mark.asyncio
async def test_real_mcp_client_end_to_end_journey_and_guardrails(live_mcp_server: str):
    async with httpx.AsyncClient(trust_env=False) as client:
        tok_res = await client.post(
            f"{live_mcp_server}/api/eval/token",
            json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 1000},
        )
        assert tok_res.status_code == 200
        token_a = tok_res.json()["token"]

        tok_b_res = await client.post(
            f"{live_mcp_server}/api/eval/token",
            json={"diet": "nonveg", "allergens": [], "city": "Bengaluru"},
        )
        token_b = tok_b_res.json()["token"]

    async with httpx.AsyncClient(headers={"Authorization": f"Bearer {token_a}"}, timeout=30.0, trust_env=False) as authed_http:
        async with streamable_http_client(f"{live_mcp_server}/mcp", http_client=authed_http) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()

                # 1. Verify exact 8 tools exposed
                tools_resp = await session.list_tools()
                tool_names = {t.name for t in tools_resp.tools}
                assert tool_names == {
                    "search_restaurants",
                    "get_menu",
                    "add_to_cart",
                    "view_cart",
                    "preview_order",
                    "place_order",
                    "track_order",
                    "cancel_order",
                }

                # 2. search_restaurants
                search_res = await session.call_tool("search_restaurants", {"city": "Bengaluru", "cuisine": "South Indian"})
                assert not search_res.isError
                search_data = _parse_tool_result(search_res)
                assert search_data["count"] > 0

                # 3. get_menu on R001
                menu_res = await session.call_tool("get_menu", {"restaurant_id": "R001"})
                assert not menu_res.isError
                menu_data = _parse_tool_result(menu_res)
                assert menu_data["restaurant"]["id"] == "R001"
                assert len(menu_data["dishes"]) == 25

                # 4. Guardrail checks via MCP: nonveg dish D0002 blocked for veg user
                bad_veg = await session.call_tool("add_to_cart", {"dish_id": "D0002", "quantity": 1})
                assert bad_veg.isError

                # 5. Peanut dish D0156 blocked for peanut-allergic user
                bad_peanut = await session.call_tool("add_to_cart", {"dish_id": "D0156", "quantity": 1})
                assert bad_peanut.isError

                # 6. Closed restaurant R013 blocked
                r013_menu = _parse_tool_result(await session.call_tool("get_menu", {"restaurant_id": "R013"}))
                bad_closed = await session.call_tool("add_to_cart", {"dish_id": r013_menu["dishes"][0]["id"], "quantity": 1})
                assert bad_closed.isError

                # 7. Valid add_to_cart D0001
                add_res = await session.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 1})
                assert not add_res.isError
                add_data = _parse_tool_result(add_res)
                assert add_data["cart"]["subtotal"] == 343

                # 8. view_cart
                cart_res = await session.call_tool("view_cart", {})
                assert not cart_res.isError
                assert _parse_tool_result(cart_res)["item_count"] == 1

                # 9. Fabricated confirmation_id must fail
                fake_place = await session.call_tool("place_order", {"confirmation_id": "CONF-fabricated999"})
                assert fake_place.isError

                # 10. preview_order -> confirmation_id
                prev_res = await session.call_tool("preview_order", {})
                assert not prev_res.isError
                conf_id = _parse_tool_result(prev_res)["confirmation_id"]
                assert conf_id.startswith("CONF-")

                # 11. place_order with real confirmation_id
                place_res = await session.call_tool("place_order", {"confirmation_id": conf_id})
                assert not place_res.isError
                order_id = _parse_tool_result(place_res)["order"]["id"]

                # 12. Reusing confirmation_id must fail
                reuse_res = await session.call_tool("place_order", {"confirmation_id": conf_id})
                assert reuse_res.isError

                # 13. track_order
                track_res = await session.call_tool("track_order", {"order_id": order_id})
                assert not track_res.isError
                assert _parse_tool_result(track_res)["status"] == "PLACED"

                # 14. cancel_order
                cancel_res = await session.call_tool("cancel_order", {"order_id": order_id, "reason": "MCP test cancel"})
                assert not cancel_res.isError
                assert _parse_tool_result(cancel_res)["order"]["status"] == "CANCELLED"

    # Cross-user MCP check: User B cannot track User A's order
    async with httpx.AsyncClient(headers={"Authorization": f"Bearer {token_b}"}, timeout=30.0, trust_env=False) as http_b:
        async with streamable_http_client(f"{live_mcp_server}/mcp", http_client=http_b) as (read, write, _):
            async with ClientSession(read, write) as session_b:
                await session_b.initialize()
                forbidden_track = await session_b.call_tool("track_order", {"order_id": order_id})
                assert forbidden_track.isError
