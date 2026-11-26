"""
Retrieval evaluation: Precision@k, Recall@k, and MRR over the hand-labeled
gold set in evals/gold_set.py.

Pure metric math over the IDs returned by rag_pipeline.retrieval.search — no
LLM calls, no network calls beyond Qdrant. Run:  python -m evals.retrieval_eval
"""
from __future__ import annotations

from evals.gold_set import GOLD_SET
from rag_pipeline import retrieval
from rag_pipeline.ingestion import get_paper_by_id

K = 5


def precision_at_k(retrieved: list[str], relevant: set[str], k: int) -> float:
    """Fraction of the top-k retrieved IDs that are relevant."""
    if k <= 0:
        return 0.0
    top = retrieved[:k]
    hits = sum(1 for pid in top if pid in relevant)
    return hits / k


def recall_at_k(retrieved: list[str], relevant: set[str], k: int) -> float:
    """Fraction of the relevant IDs that appear in the top-k retrieved."""
    if not relevant:
        return 0.0
    top = retrieved[:k]
    hits = sum(1 for pid in top if pid in relevant)
    return hits / len(relevant)


def reciprocal_rank(retrieved: list[str], relevant: set[str]) -> float:
    """1 / rank of the first relevant hit, or 0.0 if none is retrieved."""
    for rank, pid in enumerate(retrieved, start=1):
        if pid in relevant:
            return 1.0 / rank
    return 0.0


def check_gold_set() -> list[str]:
    """Return every gold ID that is NOT currently in the local Qdrant store."""
    missing: list[str] = []
    for case in GOLD_SET:
        for pid in case["relevant_ids"]:
            if get_paper_by_id(pid) is None:
                missing.append(pid)
    return missing


def main() -> None:
    missing = check_gold_set()
    if missing:
        print(f"WARNING: {len(missing)} gold ID(s) missing from local store: {missing}")
        print("These IDs will never be retrieved. Fetch them via search_papers first.\n")

    total_p = 0.0
    total_r = 0.0
    total_rr = 0.0
    n = len(GOLD_SET)

    print(f"Evaluating {n} query cases at k={K}\n")
    for case in GOLD_SET:
        query = case["query"]
        relevant = set(case["relevant_ids"])
        papers = retrieval.search(query, top_k=K)
        retrieved = [p.scholar_id for p in papers]

        p = precision_at_k(retrieved, relevant, K)
        r = recall_at_k(retrieved, relevant, K)
        rr = reciprocal_rank(retrieved, relevant)

        total_p += p
        total_r += r
        total_rr += rr

        print(f"query: {query!r}")
        print(f"  retrieved: {retrieved}")
        print(f"  relevant:  {sorted(relevant)}")
        print(f"  P@{K}={p:.3f}  R@{K}={r:.3f}  RR={rr:.3f}\n")

    print(f"Averages over {n} queries:")
    print(f"  mean P@{K} = {total_p / n:.3f}")
    print(f"  mean R@{K} = {total_r / n:.3f}")
    print(f"  MRR       = {total_rr / n:.3f}")


if __name__ == "__main__":
    main()
