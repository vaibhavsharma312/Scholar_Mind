"""
Hand-labeled retrieval gold set.

Intentionally small: a few queries with a handful of known-relevant scholar_ids
each. Consumed by evals/retrieval_eval.py to compute Precision@k, Recall@k and
MRR over the local Qdrant store. This is a sanity check for the retrieval
stack, not a benchmark — grow it as new topics land.
"""
from __future__ import annotations


GOLD_SET: list[dict] = [
    {
        "query": "graph neural network foundations",
        "relevant_ids": ["_Wb26pNhypgJ", "nLggvh8WCyEJ"],
    },
    {
        "query": "expressive power of graph neural networks",
        "relevant_ids": ["N_ml42J6KooJ", "YQSIci5sBvgJ"],
    },
    {
        "query": "graph neural networks for node classification",
        "relevant_ids": ["raQjCOmiZC4J"],
    },
]
