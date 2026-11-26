"""
MCP tool for Google Scholar author profiles.
"""
from __future__ import annotations

from mcp_server.server import mcp
from mcp_server.models import AuthorProfile, GetAuthorProfileResponse
from mcp_server.cache.redis_cache import cache
from mcp_server.scraper import serp_client


@cache(ttl=86400, model=AuthorProfile)
def _cached_author(author_name: str) -> AuthorProfile:
    """Cached wrapper - an uncached lookup costs 2 SerpAPI credits."""
    return serp_client.fetch_author_profile(author_name)


@mcp.tool
def get_author_profile(author_name: str) -> GetAuthorProfileResponse:
    """Fetch a researcher's Google Scholar profile by name: affiliation, h-index,
    i10-index, total citations, and their top papers. Use this for questions about
    a PERSON (not a paper). Fetched live via SerpAPI; cached for 24 hours."""
    return GetAuthorProfileResponse(author=_cached_author(author_name))