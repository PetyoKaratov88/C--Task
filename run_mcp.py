"""Entry point for the MCP server (stdio mode)."""

import asyncio
from app.mcp.server import run_mcp_server

if __name__ == "__main__":
    asyncio.run(run_mcp_server())
