"""Standalone external MCP client verification script against a running Twiggy server."""
import argparse
import asyncio
import json

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def run_client_test(base_url: str, token: str | None) -> None:
    base = base_url.rstrip("/")
    if not token:
        async with httpx.AsyncClient(trust_env=False) as http:
            res = await http.post(
                f"{base}/api/eval/token",
                json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 600},
            )
            res.raise_for_status()
            token = res.json()["token"]
            print(f"Obtained eval Bearer token (len={len(token)})")

    async with httpx.AsyncClient(headers={"Authorization": f"Bearer {token}"}, timeout=30.0, trust_env=False) as authed:
        async with streamable_http_client(f"{base}/mcp", http_client=authed) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                print("Connected MCP Tools:", [t.name for t in tools.tools])

                menu = await session.call_tool("get_menu", {"restaurant_id": "R001", "safe_only": True})
                print("get_menu(R001) error:", menu.isError)

                cart_add = await session.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 1})
                print("add_to_cart(D0001) error:", cart_add.isError)

                preview = await session.call_tool("preview_order", {})
                preview_data = preview.structuredContent or json.loads(preview.content[0].text)
                print("preview_order confirmation_id:", preview_data["confirmation_id"])

                placed = await session.call_tool("place_order", {"confirmation_id": preview_data["confirmation_id"]})
                placed_data = placed.structuredContent or json.loads(placed.content[0].text)
                order_id = placed_data["order"]["id"]
                print("place_order ->", order_id, placed_data["order"]["status"])

                tracked = await session.call_tool("track_order", {"order_id": order_id})
                tracked_data = tracked.structuredContent or json.loads(tracked.content[0].text)
                print("track_order ->", tracked_data["status"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Test Twiggy MCP Server as an external MCP client.")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="Backend base URL")
    parser.add_argument("--token", default=None, help="Optional Bearer token (otherwise creates eval token)")
    args = parser.parse_args()
    asyncio.run(run_client_test(args.base_url, args.token))
