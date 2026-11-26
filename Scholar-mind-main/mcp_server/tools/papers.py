"""
MCP tools for paper relationships: citations (and soon related papers/details).
"""
from __future__ import annotations

from mcp_server.server import mcp
from mcp_server.models import (
    GetCitationsResponse,
    GetPaperDetailsResponse,
    GetRelatedPapersResponse,
)
from mcp_server.cache.redis_cache import cache
from mcp_server.models import Paper
from mcp_server.scraper import serp_client
from rag_pipeline import retrieval
from rag_pipeline.ingestion import get_paper_by_id


@cache(ttl=86400, model=Paper)
def _cached_citations(scholar_id: str, max_results: int = 10) -> list[Paper]:
    """Cached wrapper so repeat lookups don't burn SerpAPI credits."""
    return serp_client.fetch_citations(scholar_id, max_results)


@mcp.tool
def get_citations(scholar_id: str, max_results: int = 10) -> GetCitationsResponse:
    """Find papers that CITE a given paper (its research impact/followers).
    Requires the paper's scholar_id (returned by search_papers). Fetches live
    from Google Scholar via SerpAPI; results are cached for 24 hours."""
    citing = _cached_citations(scholar_id, max_results)
    return GetCitationsResponse(source_id=scholar_id, citing_papers=citing)


@mcp.tool
def get_paper_details(scholar_id: str) -> GetPaperDetailsResponse:
    """Full stored metadata for ONE paper by scholar_id, from the local store.
    The paper must have been fetched previously via search_papers. Does NOT hit
    Google Scholar."""
    paper = get_paper_by_id(scholar_id)
    if paper is None:
        raise ValueError(
            f"Paper '{scholar_id}' not found in the local store. "
            "Fetch it first with search_papers."
        )
    return GetPaperDetailsResponse(paper=paper)


@mcp.tool
def get_related_papers(
    scholar_id: str | None = None,
    text: str | None = None,
    max_results: int = 5,
) -> GetRelatedPapersResponse:
    """Find stored papers semantically similar to a given paper (scholar_id) OR
    to free text (text) — provide exactly one. Searches the local store only."""
    if bool(scholar_id) == bool(text):
        raise ValueError("Provide exactly one of scholar_id or text.")
    if scholar_id:
        source = get_paper_by_id(scholar_id)
        if source is None:
            raise ValueError(
                f"Paper '{scholar_id}' not found in the local store. "
                "Fetch it first with search_papers."
            )
        query = f"{source.title}. {source.abstract or ''}"
        results = retrieval.search(query, top_k=max_results + 1)
        results = [p for p in results if p.scholar_id != scholar_id][:max_results]
    else:
        results = retrieval.search(text, top_k=max_results)
    return GetRelatedPapersResponse(related_papers=results)