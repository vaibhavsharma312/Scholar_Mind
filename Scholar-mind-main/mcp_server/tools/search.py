"""
MCP tools for searching papers.

Two thin wrappers over earlier-phase logic:
- search_papers   -> services.search_papers : fetch from Scholar/SerpAPI + ingest to Qdrant
- semantic_search -> retrieval.search        : hybrid + rerank over the LOCAL Qdrant store
"""
from __future__ import annotations

from mcp_server.server import mcp
from mcp_server.models import SearchPapersResponse, SemanticSearchResponse
from mcp_server import services
from rag_pipeline import retrieval


@mcp.tool
def search_papers(query: str, max_results: int = 10) -> SearchPapersResponse:
    """Search Google Scholar for papers matching a query. Fetches fresh results
    (via SerpAPI, with Redis caching), stores them in the vector database, and
    returns them. Use this to bring NEW papers into the system."""
    papers = services.search_papers(query, max_results=max_results)
    return SearchPapersResponse(papers=papers, total_found=len(papers), cached=False)


@mcp.tool
def semantic_search(query: str, max_results: int = 5) -> SemanticSearchResponse:
    """Concept-based search over papers ALREADY stored locally (hybrid dense +
    keyword retrieval, then cross-encoder reranking). Does NOT fetch from Scholar.
    Use this to find the most relevant papers already in the system."""
    papers = retrieval.search(query, top_k=max_results)
    return SemanticSearchResponse(papers=papers)