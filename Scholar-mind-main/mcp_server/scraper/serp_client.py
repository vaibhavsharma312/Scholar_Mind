"""
SerpAPI fallback for Google Scholar — a reliable API (free tier: 250 searches/month).
Used when direct scraping via 'scholarly' is blocked.
"""
from __future__ import annotations

import logging

from serpapi import GoogleSearch

from mcp_server.config import settings
from mcp_server.models import Paper
from mcp_server.scraper.exceptions import NetworkError, RateLimitError
from mcp_server.models import AuthorProfile, Paper
from mcp_server.scraper.exceptions import NetworkError, ParseError, RateLimitError

logger = logging.getLogger(__name__)


def _to_paper(result: dict) -> Paper:
    """Convert one SerpAPI Google-Scholar result into our Paper model."""
    pub_info = result.get("publication_info", {})
    authors = [a.get("name") for a in pub_info.get("authors", []) if a.get("name")]

    # Year usually appears only in the summary string, e.g. "A Author - Journal, 2020 - x.com"
    year = None
    for token in pub_info.get("summary", "").replace(",", " ").split():
        if token.isdigit() and len(token) == 4 and token.startswith(("19", "20")):
            year = int(token)
            break

    cited_by = result.get("inline_links", {}).get("cited_by", {})
    resources = result.get("resources", [])
    pdf_url = resources[0].get("link") if resources else None

    return Paper(
        scholar_id=result.get("result_id") or result.get("title", "Untitled"),
        title=result.get("title", "Untitled"),
        authors=authors,
        year=year,
        abstract=result.get("snippet"),
        citation_count=cited_by.get("total", 0) or 0,
        url=result.get("link"),
        pdf_url=pdf_url,
    )


def search_serpapi(query: str, max_results: int = 10) -> list[Paper]:
    """Search Google Scholar via SerpAPI and return Paper objects."""
    if not settings.serpapi_key:
        raise RateLimitError("No SERPAPI_KEY set; cannot use SerpAPI fallback.")

    params = {
        "engine": "google_scholar",
        "q": query,
        "api_key": settings.serpapi_key,
        "num": max_results,
    }
    try:
        data = GoogleSearch(params).get_dict()
    except Exception as exc:
        raise NetworkError(f"SerpAPI request failed: {exc}") from exc

    if "error" in data:
        raise RateLimitError(f"SerpAPI error: {data['error']}")

    results = data.get("organic_results", [])
    return [_to_paper(r) for r in results[:max_results]]

def fetch_citations(scholar_id: str, max_results: int = 10) -> list[Paper]:
    """Fetch papers that cite the given paper, via SerpAPI's 'cites' lookup."""
    if not settings.serpapi_key:
        raise RateLimitError("No SERPAPI_KEY set; cannot fetch citations.")

    params = {
        "engine": "google_scholar",
        "cites": scholar_id,          # <- instead of q=..., this asks "who cites this?"
        "api_key": settings.serpapi_key,
        "num": max_results,
    }
    try:
        data = GoogleSearch(params).get_dict()
    except Exception as exc:
        raise NetworkError(f"SerpAPI citations request failed: {exc}") from exc

    if "error" in data:
        raise RateLimitError(f"SerpAPI error: {data['error']}")

    results = data.get("organic_results", [])
    return [_to_paper(r) for r in results[:max_results]]

def fetch_author_profile(author_name: str, top_n_papers: int = 5) -> "AuthorProfile":
    """Two-step author lookup: find the author_id by name, then fetch the profile."""
    if not settings.serpapi_key:
        raise RateLimitError("No SERPAPI_KEY set; cannot fetch author profile.")

    # Step 1 - resolve name -> author_id via the regular Scholar search engine.
    # (google_scholar_profiles was discontinued after Google put profile search behind login.)
    try:
        search = GoogleSearch({
            "engine": "google_scholar",
            "q": f'author:"{author_name}"',
            "api_key": settings.serpapi_key,
        }).get_dict()
    except Exception as exc:
        raise NetworkError(f"SerpAPI profile search failed: {exc}") from exc

    if "error" in search:
        raise RateLimitError(f"SerpAPI error: {search['error']}")

    target_surname = author_name.split()[-1].lower()
    author_id: str | None = None
    for result in search.get("organic_results", []):
        for a in (result.get("publication_info") or {}).get("authors") or []:
            tokens = (a.get("name") or "").split()
            if tokens and tokens[-1].lower() == target_surname and a.get("author_id"):
                author_id = a["author_id"]
                break
        if author_id:
            break
    if not author_id:
        raise ParseError(f"No Scholar author_id found for '{author_name}'.")

    # Step 2 - author_id -> full profile
    try:
        data = GoogleSearch({
            "engine": "google_scholar_author",
            "author_id": author_id,
            "api_key": settings.serpapi_key,
        }).get_dict()
    except Exception as exc:
        raise NetworkError(f"SerpAPI author fetch failed: {exc}") from exc

    if "error" in data:
        raise RateLimitError(f"SerpAPI error: {data['error']}")

    author = data.get("author", {})

    # Bibliometrics live in a 3-row table: citations, h_index, i10_index
    metrics: dict[str, int | None] = {}
    for row in data.get("cited_by", {}).get("table", []):
        for key, values in row.items():          # e.g. {"h_index": {"all": 55, ...}}
            metrics[key] = values.get("all")

    top_papers = []
    for art in data.get("articles", [])[:top_n_papers]:
        authors_str = art.get("authors") or ""   # comma-joined string here, not a list
        try:
            year = int(art.get("year")) if art.get("year") else None
        except (ValueError, TypeError):
            year = None
        top_papers.append(Paper(
            scholar_id=art.get("citation_id") or art.get("title", "Untitled"),
            title=art.get("title", "Untitled"),
            authors=[a.strip() for a in authors_str.split(",") if a.strip()],
            year=year,
            citation_count=(art.get("cited_by", {}) or {}).get("value") or 0,
            url=art.get("link"),
            venue=art.get("publication"),
        ))

    return AuthorProfile(
        name=author.get("name", author_name),
        affiliation=author.get("affiliations"),
        h_index=metrics.get("h_index"),
        i10_index=metrics.get("i10_index"),
        total_citations=metrics.get("citations"),
        top_papers=top_papers,
    )