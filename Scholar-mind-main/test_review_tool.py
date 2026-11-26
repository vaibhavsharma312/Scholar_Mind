"""Smoke test for the real generate_literature_review MCP tool (Phase 4 chunk 4)."""
import asyncio
import logging

from fastmcp import Client

from mcp_server.server import mcp


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")

    async with Client(mcp) as client:
        tools = await client.list_tools()
        tool_names = [t.name for t in tools]
        print("Registered tools:", tool_names)
        assert "generate_literature_review" in tool_names, "tool not registered"

        print("\nCalling generate_literature_review('graph neural networks', max_papers=10)...")
        result = await client.call_tool(
            "generate_literature_review",
            {"topic": "graph neural networks", "max_papers": 10},
        )
        data = getattr(result, "data", result)

        print("\niterations:", data.iterations)
        print("papers_used count:", len(data.papers_used))
        print("gaps_identified:", data.gaps_identified)
        print("\nreview_markdown (first ~1200 chars):")
        print((data.review_markdown or "")[:1200])


if __name__ == "__main__":
    asyncio.run(main())
