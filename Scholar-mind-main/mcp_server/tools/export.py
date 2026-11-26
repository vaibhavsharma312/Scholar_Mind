"""
MCP tool for exporting locally-stored papers to bibtex/json/csv.
"""
from __future__ import annotations

import csv
import io
import json
import re

from mcp_server.server import mcp
from mcp_server.models import BulkExportResponse, ExportFormat, Paper
from rag_pipeline import ingestion


def _slug(text: str) -> str:
    """Lowercased, alphanumeric-only fragment used to build a BibTeX citation key."""
    return re.sub(r"[^a-z0-9]", "", text.lower())


def _cite_key(paper: Paper) -> str:
    """First-author surname + year + first title word (each slugified), or scholar_id as fallback."""
    if paper.authors and paper.year and paper.title:
        first_author_tokens = paper.authors[0].split()
        title_tokens = paper.title.split()
        if first_author_tokens and title_tokens:
            key = f"{_slug(first_author_tokens[-1])}{paper.year}{_slug(title_tokens[0])}"
            if key:
                return key
    return paper.scholar_id


def _to_bibtex(papers: list[Paper]) -> str:
    """One @article entry per paper; None/empty fields are omitted."""
    entries: list[str] = []
    for p in papers:
        fields: list[str] = []
        if p.title:
            fields.append(f"  title = {{{p.title}}}")
        if p.authors:
            fields.append(f"  author = {{{' and '.join(p.authors)}}}")
        if p.year:
            fields.append(f"  year = {{{p.year}}}")
        if p.url:
            fields.append(f"  url = {{{p.url}}}")
        entries.append(f"@article{{{_cite_key(p)},\n" + ",\n".join(fields) + "\n}")
    return "\n\n".join(entries)


def _to_csv(papers: list[Paper]) -> str:
    """CSV: scholar_id, title, authors (joined with '; '), year, citation_count, venue, url."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["scholar_id", "title", "authors", "year", "citation_count", "venue", "url"])
    for p in papers:
        writer.writerow([
            p.scholar_id,
            p.title,
            "; ".join(p.authors),
            p.year if p.year is not None else "",
            p.citation_count,
            p.venue or "",
            p.url or "",
        ])
    return buf.getvalue()


@mcp.tool
def bulk_export(
    scholar_ids: list[str],
    format: ExportFormat = ExportFormat.bibtex,
) -> BulkExportResponse:
    """Export papers ALREADY in the local store (fetched previously via
    search_papers) as a formatted string. Does not hit Google Scholar.
    Supported formats: bibtex, json, csv."""
    papers = [p for p in (ingestion.get_paper_by_id(sid) for sid in scholar_ids) if p is not None]
    if not papers:
        raise ValueError("None of the provided scholar_ids were found in the local store.")

    if format == ExportFormat.json:
        content = json.dumps([p.model_dump() for p in papers], indent=2)
    elif format == ExportFormat.csv:
        content = _to_csv(papers)
    else:
        content = _to_bibtex(papers)
    return BulkExportResponse(format=format, content=content)
