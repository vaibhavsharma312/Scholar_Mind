"""Structured exceptions so callers can react to different failure types."""
from __future__ import annotations


class ScraperError(Exception):
    """Base class for all scraper errors."""


class RateLimitError(ScraperError):
    """Google blocked or rate-limited us (e.g. 429/403, or repeated failures)."""


class ParseError(ScraperError):
    """A result came back but we couldn't turn it into a Paper."""


class NetworkError(ScraperError):
    """A network-level failure (connection refused, timeout, etc.)."""