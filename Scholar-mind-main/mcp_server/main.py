"""
ScholarMind MCP server — entry point.

Run modes (venv activated):
    python -m mcp_server.main          # stdio (default; what Claude Desktop launches)
    python -m mcp_server.main --http   # streamable-http on 127.0.0.1:8080

The server instance and all tools live in mcp_server/server.py, so running this
file as __main__ never double-imports the app.
"""
from __future__ import annotations

import sys

from mcp_server.server import mcp


def main() -> None:
    if "--http" in sys.argv:
        mcp.run(transport="streamable-http", host="127.0.0.1", port=8080)
    else:
        mcp.run()  # stdio — the default


if __name__ == "__main__":
    main()