"""
RAG ingestion — store papers in Qdrant as searchable vectors.

For each paper we embed 'title + abstract' into a 384-d vector and upsert it into the
'scholar_papers' collection. Each point gets a deterministic ID derived from its
scholar_id, so re-ingesting the same paper OVERWRITES it instead of duplicating —
that is our deduplication.
"""
from __future__ import annotations

import uuid
from functools import lru_cache

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

from mcp_server.config import settings
from mcp_server.models import Paper
from rag_pipeline.embeddings import embed_texts, EMBEDDING_DIM

COLLECTION_NAME = "scholar_papers"


@lru_cache(maxsize=1)
def get_client() -> QdrantClient:
    """Connect to the Qdrant container once and reuse the connection."""
    return QdrantClient(url=settings.qdrant_url)


def ensure_collection() -> None:
    """Create the 'scholar_papers' collection if it doesn't already exist."""
    client = get_client()
    existing = [c.name for c in client.get_collections().collections]
    if COLLECTION_NAME not in existing:
        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(size=EMBEDDING_DIM, distance=Distance.COSINE),
        )


def _point_id(scholar_id: str) -> str:
    """Same scholar_id always maps to the same point ID (enables overwrite-as-dedup)."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, scholar_id))


def ingest_papers(papers: list[Paper]) -> int:
    """Embed and store papers in Qdrant. Returns how many were upserted."""
    if not papers:
        return 0
    ensure_collection()
    client = get_client()

    # The text we embed: title + abstract (always present for every paper)
    texts = [f"{p.title}. {p.abstract or ''}".strip() for p in papers]
    vectors = embed_texts(texts)

    points = [
        PointStruct(
            id=_point_id(p.scholar_id),
            vector=vector,
            payload={
                "scholar_id": p.scholar_id,
                "title": p.title,
                "authors": p.authors,
                "year": p.year,
                "citation_count": p.citation_count,
                "url": p.url,
                "abstract": p.abstract,
                "chunk_index": 0,
            },
        )
        for p, vector in zip(papers, vectors)
    ]

    client.upsert(collection_name=COLLECTION_NAME, points=points)
    return len(points)


def get_paper_by_id(scholar_id: str) -> Paper | None:
    """Look up a single stored paper by its scholar_id. Returns None if not found."""
    ensure_collection()
    client = get_client()
    points = client.retrieve(
        collection_name=COLLECTION_NAME,
        ids=[_point_id(scholar_id)],
        with_payload=True,
    )
    if not points:
        return None
    pl = points[0].payload or {}
    return Paper(
        scholar_id=pl["scholar_id"],
        title=pl["title"],
        authors=pl.get("authors") or [],
        year=pl.get("year"),
        citation_count=pl.get("citation_count") or 0,
        url=pl.get("url"),
        abstract=pl.get("abstract"),
    )


def search_similar(query: str, limit: int = 5) -> list[Paper]:
    """Embed a query and return the most semantically similar stored papers."""
    ensure_collection()
    client = get_client()
    query_vector = embed_texts([query])[0]
    hits = client.query_points(
        collection_name=COLLECTION_NAME,
        query=query_vector,
        limit=limit,
        with_payload=True,
    ).points
    results = []
    for hit in hits:
        pl = hit.payload
        results.append(
            Paper(
                scholar_id=pl["scholar_id"],
                title=pl["title"],
                authors=pl.get("authors") or [],
                year=pl.get("year"),
                citation_count=pl.get("citation_count") or 0,
                url=pl.get("url"),
                abstract=pl.get("abstract"),
                similarity_score=hit.score,
            )
        )
    return results