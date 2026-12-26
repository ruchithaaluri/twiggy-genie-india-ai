"""Standalone entrypoint to run the Twiggy MCP Server independently on port 8001."""
import os
import uvicorn

from app.mcp_server.server import create_twiggy_mcp


def main() -> None:
    mcp = create_twiggy_mcp()
    mcp.settings.streamable_http_path = "/mcp"
    app = mcp.streamable_http_app()
    port = int(os.environ.get("MCP_PORT", "8001"))
    uvicorn.run(app, host="0.0.0.0", port=port)


if __name__ == "__main__":
    main()
