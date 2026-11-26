"""
Smoke test for the MCP server — lists tools, shows one auto-generated schema,
and calls tools end-to-end via the in-memory client.

Run (venv active):  python smoke_test.py
"""
import asyncio

from fastmcp import Client

from mcp_server.server import mcp


async def main() -> None:
    async with Client(mcp) as client:
        tools = await client.list_tools()
        print("Registered tools:", [t.name for t in tools])

        sp = next(t for t in tools if t.name == "search_papers")
        print("\nsearch_papers input schema:")
        print(sp.inputSchema)

        print("\nCalling semantic_search('graph neural networks')...")
        result = await client.call_tool(
            "semantic_search", {"query": "graph neural networks", "max_results": 3}
        )
        print("Result:", getattr(result, "data", result))

        print("\nCalling get_citations (Zhou 2020)...")
        result = await client.call_tool(
            "get_citations", {"scholar_id": "nLggvh8WCyEJ", "max_results": 3}
        )
        print("Result:", getattr(result, "data", result))

        # ---- new: step 4 ----
        print("\nCalling get_author_profile('Yoshua Bengio')...")
        result = await client.call_tool(
            "get_author_profile", {"author_name": "Yoshua Bengio"}
        )
        print("Result:", getattr(result, "data", result))

        print("\nCalling get_paper_details('nLggvh8WCyEJ')...")
        result = await client.call_tool(
            "get_paper_details", {"scholar_id": "nLggvh8WCyEJ"}
        )
        print("Result:", getattr(result, "data", result))

        print("\nCalling get_related_papers(scholar_id='nLggvh8WCyEJ', max_results=3)...")
        result = await client.call_tool(
            "get_related_papers", {"scholar_id": "nLggvh8WCyEJ", "max_results": 3}
        )
        print("Result:", getattr(result, "data", result))

        print("\nCalling bulk_export(['nLggvh8WCyEJ'], 'bibtex')...")
        result = await client.call_tool(
            "bulk_export", {"scholar_ids": ["nLggvh8WCyEJ"], "format": "bibtex"}
        )
        print("Result:", getattr(result, "data", result))

        print("\nCalling generate_literature_review('graph neural networks')...")
        result = await client.call_tool(
            "generate_literature_review", {"topic": "graph neural networks"}
        )
        print("Result:", getattr(result, "data", result))


if __name__ == "__main__":
    asyncio.run(main())