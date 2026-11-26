"""
Orchestration layer: the full search_papers flow.

Ties the pieces together — fetch papers (cached scrape + SerpAPI fallback), store them
in Qdrant as embeddings, and return them. This is the core that the MCP `search_papers`
tool and the FastAPI `/search` endpoint will call in later phases.
"""
from __future__ import annotations

import logging

from mcp_server.models import Paper
from mcp_server.scraper.search import fetch_papers
from rag_pipeline.ingestion import ingest_papers

logger = logging.getLogger(__name__)


def search_papers(query: str, max_results: int = 10) -> list[Paper]:
    """Fetch papers for a query (cached) and store them in Qdrant, then return them."""
    papers = fetch_papers(query, max_results)
    if papers:
        count = ingest_papers(papers)
        logger.info("Stored %d papers in Qdrant for query '%s'", count, query)
    return papers