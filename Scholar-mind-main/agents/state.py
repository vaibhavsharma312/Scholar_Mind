"""
LangGraph state for the ScholarMind research agent.

Fields are grouped conceptually (inputs / working / output) but live at one
level in the TypedDict. total=False so intermediate nodes only need to write
the keys they produce.
"""
from __future__ import annotations

from typing import Optional, TypedDict

from mcp_server.models import Paper


class ResearchState(TypedDict, total=False):
    # inputs
    topic: str
    depth: str
    year_from: Optional[int]
    max_papers: int

    # working
    sub_queries: list[str]
    papers: list[Paper]
    clusters: list[dict]
    draft: str
    critique: str
    gaps: list[str]
    iteration: int

    # output
    review_markdown: str
    papers_used: list[Paper]
