"""
Retrieval — hybrid search over the stored papers.

- bm25_search:   sparse keyword search (Step 1)
- hybrid_search: dense + BM25 fused with Reciprocal Rank Fusion (Step 2)
Dense vector search itself lives in ingestion.search_similar.
"""
from __future__ import annotations
from functools import lru_cache
from sentence_transformers import CrossEncoder


import re
from collections import defaultdict

from rank_bm25 import BM25Okapi

from mcp_server.models import Paper
from rag_pipeline.ingestion import (
    COLLECTION_NAME,
    ensure_collection,
    get_client,
    search_similar,
)

RRF_K = 60  # standard RRF constant; softens the gap between adjacent ranks


def _tokenize(text: str) -> list[str]:
    """Lowercase and split into word tokens, dropping punctuation."""
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def _load_all_papers() -> list[Paper]:
    """Pull every stored paper out of Qdrant (payloads only) to build a keyword index."""
    ensure_collection()
    client = get_client()
    papers: list[Paper] = []
    offset = None
    while True:
        points, offset = client.scroll(
            collection_name=COLLECTION_NAME,
            with_payload=True,
            with_vectors=False,
            limit=256,
            offset=offset,
        )
        for point in points:
            pl = point.payload
            papers.append(
                Paper(
                    scholar_id=pl["scholar_id"],
                    title=pl["title"],
                    authors=pl.get("authors") or [],
                    year=pl.get("year"),
                    citation_count=pl.get("citation_count") or 0,
                    url=pl.get("url"),
                    abstract=pl.get("abstract"),
                )
            )
        if offset is None:
            break
    return papers


def bm25_search(query: str, limit: int = 20) -> list[Paper]:
    """Keyword (BM25) search over all stored papers."""
    papers = _load_all_papers()
    if not papers:
        return []
    corpus = [_tokenize(f"{p.title} {p.abstract or ''}") for p in papers]
    bm25 = BM25Okapi(corpus)
    scores = bm25.get_scores(_tokenize(query))
    ranked = sorted(zip(papers, scores), key=lambda pair: pair[1], reverse=True)
    results = []
    for paper, score in ranked[:limit]:
        paper.similarity_score = float(score)
        results.append(paper)
    return results


def hybrid_search(query: str, limit: int = 20, pool: int = 50) -> list[Paper]:
    """Dense + BM25 search, fused with Reciprocal Rank Fusion (RRF)."""
    dense_results = search_similar(query, limit=pool)   # ranked by meaning
    sparse_results = bm25_search(query, limit=pool)     # ranked by keywords

    rrf_scores: dict[str, float] = defaultdict(float)
    papers_by_id: dict[str, Paper] = {}

    for ranked_list in (dense_results, sparse_results):
        for rank, paper in enumerate(ranked_list, start=1):
            rrf_scores[paper.scholar_id] += 1.0 / (RRF_K + rank)
            papers_by_id.setdefault(paper.scholar_id, paper)

    ranked_ids = sorted(rrf_scores, key=lambda sid: rrf_scores[sid], reverse=True)
    results = []
    for scholar_id in ranked_ids[:limit]:
        paper = papers_by_id[scholar_id]
        paper.similarity_score = rrf_scores[scholar_id]   # store the fused RRF score
        results.append(paper)
    return results
CROSS_ENCODER_NAME = "cross-encoder/ms-marco-MiniLM-L-6-v2"


@lru_cache(maxsize=1)
def get_cross_encoder() -> CrossEncoder:
    """Load the reranker model once and reuse it."""
    return CrossEncoder(CROSS_ENCODER_NAME)


def rerank(query: str, papers: list[Paper], top_k: int = 5) -> list[Paper]:
    """Precisely re-score candidate papers against the query with the cross-encoder."""
    if not papers:
        return []
    model = get_cross_encoder()
    pairs = [(query, f"{p.title}. {p.abstract or ''}") for p in papers]
    scores = model.predict(pairs)
    ranked = sorted(zip(papers, scores), key=lambda pair: pair[1], reverse=True)
    results = []
    for paper, score in ranked[:top_k]:
        paper.similarity_score = float(score)
        results.append(paper)
    return results


def search(query: str, top_k: int = 5) -> list[Paper]:
    """Full Phase 2 retrieval: hybrid (dense + BM25 + RRF) then cross-encoder rerank."""
    candidates = hybrid_search(query, limit=20)
    return rerank(query, candidates, top_k=top_k)