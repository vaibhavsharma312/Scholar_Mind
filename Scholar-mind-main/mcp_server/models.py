"""
Shared Pydantic models for ScholarMind — the single source of truth for all data shapes.

Contract-first rule: every tool, the scraper, the RAG pipeline, and the agents
import the models defined here. Never redefine Paper or any tool I/O elsewhere.
"""
from __future__ import annotations

from enum import Enum
from pydantic import BaseModel, Field


# --------------------------------------------------------------------------
# Enums — fixed sets of allowed values
# --------------------------------------------------------------------------
class SortBy(str, Enum):
    relevance = "relevance"
    date = "date"
    citations = "citations"


class ExportFormat(str, Enum):
    bibtex = "bibtex"
    json = "json"
    csv = "csv"


class ReviewDepth(str, Enum):
    shallow = "shallow"
    deep = "deep"


# --------------------------------------------------------------------------
# Core domain model — the canonical paper record used EVERYWHERE
# --------------------------------------------------------------------------
class Paper(BaseModel):
    """A single academic paper. scholar_id is the primary key used for deduplication."""
    scholar_id: str = Field(..., description="Stable Google Scholar ID; dedup key.")
    title: str
    authors: list[str] = Field(default_factory=list)
    year: int | None = Field(default=None, description="Publication year, if known.")
    abstract: str | None = None
    citation_count: int = Field(default=0, ge=0)
    url: str | None = None
    pdf_url: str | None = None
    venue: str | None = Field(default=None, description="Journal or conference name.")
    similarity_score: float | None = Field(
        default=None, description="Cosine relevance (0-1), set by semantic/related search."
    )


class AuthorProfile(BaseModel):
    """An author's Scholar profile and key bibliometrics."""
    name: str
    affiliation: str | None = None
    h_index: int | None = None
    i10_index: int | None = None
    total_citations: int | None = None
    top_papers: list[Paper] = Field(default_factory=list)


# --------------------------------------------------------------------------
# Tool I/O models — one request + response pair per MCP tool
# --------------------------------------------------------------------------
class SearchPapersRequest(BaseModel):
    """Input for search_papers."""
    query: str
    year_from: int | None = None
    year_to: int | None = None
    sort_by: SortBy = SortBy.relevance
    max_results: int = Field(default=10, ge=1, le=50)


class SearchPapersResponse(BaseModel):
    papers: list[Paper]
    total_found: int
    cached: bool = False


class GetPaperDetailsRequest(BaseModel):
    """Input for get_paper_details. Provide at least one of scholar_id or url."""
    scholar_id: str | None = None
    url: str | None = None


class GetPaperDetailsResponse(BaseModel):
    paper: Paper


class GetCitationsRequest(BaseModel):
    """Input for get_citations."""
    scholar_id: str
    max_results: int = Field(default=20, ge=1, le=100)


class GetCitationsResponse(BaseModel):
    source_id: str
    citing_papers: list[Paper]
    citation_velocity: float | None = Field(
        default=None, description="Average citations gained per year."
    )


class GetAuthorProfileRequest(BaseModel):
    """Input for get_author_profile."""
    author_name: str


class GetAuthorProfileResponse(BaseModel):
    author: AuthorProfile


class GetRelatedPapersRequest(BaseModel):
    """Input for get_related_papers. Provide scholar_id OR free-text description."""
    scholar_id: str | None = None
    text: str | None = None
    max_results: int = Field(default=5, ge=1, le=50)


class GetRelatedPapersResponse(BaseModel):
    related_papers: list[Paper]


class SemanticSearchRequest(BaseModel):
    """Input for semantic_search (concept-based search over local Qdrant)."""
    query: str
    max_results: int = Field(default=5, ge=1, le=50)


class SemanticSearchResponse(BaseModel):
    papers: list[Paper]


class GenerateLiteratureReviewRequest(BaseModel):
    """Input for the agentic generate_literature_review tool."""
    topic: str
    depth: ReviewDepth = ReviewDepth.shallow
    year_from: int | None = None
    max_papers: int = Field(default=20, ge=1, le=100)


class GenerateLiteratureReviewResponse(BaseModel):
    topic: str
    review_markdown: str
    papers_used: list[Paper]
    iterations: int
    gaps_identified: list[str] = Field(default_factory=list)


class BulkExportRequest(BaseModel):
    """Input for bulk_export."""
    scholar_ids: list[str]
    format: ExportFormat = ExportFormat.bibtex


class BulkExportResponse(BaseModel):
    format: ExportFormat
    content: str