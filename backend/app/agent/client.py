import json
from contextlib import asynccontextmanager
from typing import Any

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from app.config import get_settings


class McpToolBridge:
    """
    Connects Genie to the Twiggy MCP Server over Streamable HTTP using the
    official MCP Python SDK and the authenticated user's Bearer token.
    """

    def __init__(self, bearer_token: str, mcp_url: str | None = None, asgi_app: Any = None):
        self.bearer_token = bearer_token
        self.mcp_url = (mcp_url or get_settings().resolved_mcp_server_url).rstrip("/")
        self.asgi_app = asgi_app

    @asynccontextmanager
    async def session(self):
        headers = {"Authorization": f"Bearer {self.bearer_token}"}
        client_kwargs: dict[str, Any] = {"headers": headers, "timeout": 30.0, "trust_env": False}
        if self.asgi_app is not None:
            client_kwargs["transport"] = httpx.ASGITransport(app=self.asgi_app)
            url = "http://testserver/mcp"
        else:
            url = self.mcp_url

        async with httpx.AsyncClient(**client_kwargs) as http_client:
            async with streamable_http_client(url, http_client=http_client) as (read, write, _):
                async with ClientSession(read, write) as mcp_session:
                    await mcp_session.initialize()
                    yield mcp_session

    @staticmethod
    def parse_result(res: Any) -> dict[str, Any]:
        if getattr(res, "structuredContent", None) is not None:
            data = res.structuredContent
        else:
            text = "".join(getattr(c, "text", "") for c in (res.content or []))
            try:
                data = json.loads(text) if text else {}
            except json.JSONDecodeError:
                data = {"raw_text": text}
        return {"is_error": bool(res.isError), "data": data}
