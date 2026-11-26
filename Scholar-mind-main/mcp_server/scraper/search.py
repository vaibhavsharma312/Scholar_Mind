"""Top-level paper search: try Google Scholar scraping, fall back to SerpAPI. Cached."""
from __future__ import annotations

import logging

from mcp_server.cache.redis_cache import cache
from mcp_server.config import settings
from mcp_server.models import Paper
from mcp_server.scraper.exceptions import NetworkError, RateLimitError
from mcp_server.scraper.scholarly_client import search_scholar
from mcp_server.scraper.serp_client import search_serpapi

logger = logging.getLogger(__name__)


@cache(ttl=86400, model=Paper)
def fetch_papers(query: str, max_results: int = 10) -> list[Paper]:
    """Fetch papers for a query (cached), using Scholar with a SerpAPI fallback."""
    if settings.scholar_scraping_enabled:
        try:
            papers = search_scholar(query, max_results)
            if papers:
                return papers
            logger.warning("Scholar returned nothing; trying SerpAPI.")
        except (RateLimitError, NetworkError) as exc:
            logger.warning("Scholar failed (%s); falling back to SerpAPI.", exc)

    return search_serpapi(query, max_results)