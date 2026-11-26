"""
Embedding model wrapper — turns text into 384-dimensional vectors.

The SAME model must embed both stored papers and search queries, or 'nearness'
in vector space is meaningless. We load it once and reuse it everywhere.
"""
from __future__ import annotations

from functools import lru_cache

from sentence_transformers import SentenceTransformer

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_DIM = 384  # this model outputs 384 numbers per piece of text


@lru_cache(maxsize=1)
def get_model() -> SentenceTransformer:
    """Load the embedding model once and keep it in memory (loading is slow)."""
    return SentenceTransformer(MODEL_NAME)


def embed_text(text: str) -> list[float]:
    """Turn one string into a single 384-dimensional vector."""
    vector = get_model().encode(text, normalize_embeddings=True)
    return vector.tolist()


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Turn many strings into vectors in one batch (much faster than one-by-one)."""
    vectors = get_model().encode(texts, normalize_embeddings=True)
    return vectors.tolist()