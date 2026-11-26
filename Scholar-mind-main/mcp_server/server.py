"""
The ScholarMind FastMCP server instance and tool registration.

`mcp` is the single server object the whole project shares. Tool modules under
mcp_server/tools/ import it and attach tools with @mcp.tool; this file imports
those modules at the bottom so their decorators run.
"""
from __future__ import annotations

from fastmcp import FastMCP

mcp = FastMCP("ScholarMind")


@mcp.tool
def ping() -> str:
    """Health check. Returns 'pong' so a client can confirm the server is alive."""
    return "pong"


# --- Tool registration -----------------------------------------------------
# Importing each tool module runs its @mcp.tool decorators, attaching the tools
# to `mcp`. Imported purely for that side effect (hence the noqa).
from mcp_server.tools import search  # noqa: E402,F401
from mcp_server.tools import search, papers  # noqa: E402,F401
from mcp_server.tools import search, papers, authors  # noqa: E402,F401
from mcp_server.tools import search, papers, authors, export, review  # noqa: E402,F401