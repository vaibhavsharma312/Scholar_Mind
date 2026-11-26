"""
Google Scholar scraper built on the 'scholarly' library.

Fetches search results and converts each into our canonical Paper model, with
retries, exponential backoff, and jitter to survive Google's bot-blocking.
"""
from __future__ import annotations

import hashlib
import logging
import random
import time

from scholarly import scholarly

from mcp_server.models import Paper
from mcp_server.scraper.exceptions import RateLimitError

logger = logging.getLogger(__name__)

MAX_RETRIES = 3
BACKOFF_SECONDS = [1, 2, 4]   # how long to wait after each failed attempt


def _make_scholar_id(title: str) -> str:
    """No stable ID is in Scholar snippets, so derive one from the title (stable dedup)."""
    digest = hashlib.md5(title.lower().strip().encode()).hexdigest()[:16]
    return f"gs_{digest}"


def _to_paper(result: dict) -> Paper:
    """Convert one raw 'scholarly' result dict into our Paper model."""
    bib = result.get("bib", {})

    # authors can be a list or an ' and '-joined string
    authors = bib.get("author", [])
    if isinstance(authors, str):
        authors = [a.strip() for a in authors.split(" and ") if a.strip()]

    # year is a string like "2017" (or missing)
    raw_year = bib.get("pub_year")
    try:
        year = int(raw_year) if raw_year else None
    except (ValueError, TypeError):
        year = None

    title = bib.get("title") or "Untitled"
    return Paper(
        scholar_id=_make_scholar_id(title),
        title=title,
        authors=authors or [],
        year=year,
        abstract=bib.get("abstract"),
        citation_count=result.get("num_citations", 0) or 0,
        url=result.get("pub_url"),
        pdf_url=result.get("eprint_url"),
        venue=bib.get("venue"),
    )


def search_scholar(query: str, max_results: int = 10) -> list[Paper]:
    """Search Google Scholar and return a list of Paper objects."""
    last_error: Exception | None = None

    for attempt in range(MAX_RETRIES):
        try:
            results = scholarly.search_pubs(query)
            papers: list[Paper] = []
            for i, result in enumerate(results):
                if i >= max_results:
                    break
                try:
                    papers.append(_to_paper(result))
                except Exception as exc:           # one bad result shouldn't kill the batch
                    logger.warning("Skipping unparseable result: %s", exc)
            return papers

        except Exception as exc:
            last_error = exc
            base = BACKOFF_SECONDS[min(attempt, len(BACKOFF_SECONDS) - 1)]
            wait = base + random.uniform(2, 5)     # backoff + jitter
            logger.warning(
                "Scholar attempt %d/%d failed (%s). Retrying in %.1fs...",
                attempt + 1, MAX_RETRIES, exc, wait,
            )
            time.sleep(wait)

    raise RateLimitError(f"Google Scholar failed after {MAX_RETRIES} attempts: {last_error}")