"""
MCP tool: generate_literature_review — the real Phase 4 multi-agent tool.

Runs the LangGraph agent (decompose -> fetch -> dedup -> cluster -> draft ->
critic -> [refine loop]) and maps the final state onto GenerateLiteratureReviewResponse.
The agent is synchronous and blocking (SerpAPI + Qdrant + LLM I/O), so we
offload it to a worker thread via anyio.to_thread.run_sync to keep the MCP
event loop responsive.
"""
from __future__ import annotations

import anyio

from agents.graph import run_agent
from mcp_server.models import GenerateLiteratureReviewResponse, ReviewDepth
from mcp_server.server import mcp


@mcp.tool
async def generate_literature_review(
    topic: str,
    depth: ReviewDepth = ReviewDepth.shallow,
    year_from: int | None = None,
    max_papers: int = 20,
) -> GenerateLiteratureReviewResponse:
    """Generate a full literature review on a topic via a multi-agent LangGraph pipeline.

    The agent decomposes the topic into sub-queries, retrieves papers from Google
    Scholar (via SerpAPI, cached in Redis + Qdrant), deduplicates and clusters
    them thematically, drafts a markdown review, then runs a critic that
    identifies gaps and can trigger up to `max_agent_iterations` refinement
    passes before finalising. Depth controls how aggressively later chunks
    expand the corpus. Costs real SerpAPI credits + LLM calls on cache misses.
    """
    depth_value = depth.value if isinstance(depth, ReviewDepth) else str(depth)
    final = await anyio.to_thread.run_sync(
        lambda: run_agent(
            topic,
            depth=depth_value,
            year_from=year_from,
            max_papers=max_papers,
        )
    )
    return GenerateLiteratureReviewResponse(
        topic=topic,
        review_markdown=final.get("review_markdown", ""),
        papers_used=final.get("papers", []),
        iterations=final.get("iteration", 0),
        gaps_identified=final.get("gaps", []),
    )
