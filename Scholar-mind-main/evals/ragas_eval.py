"""
RAGAS evaluation of generated literature reviews.

Runs the full LangGraph agent once per topic (expensive: real SerpAPI credits +
LLM calls), then uses ragas to judge each review on:
  - Faithfulness             — does the review make claims supported by contexts?
  - ResponseRelevancy        — is the review actually about the topic?
  - LLMContextPrecisionWithoutReference — reference-free context precision.

The judge LLM is our free-tier model (Groq primary, Gemini fallback), so the
scores are directional signal, not authoritative ground truth. Run:
  python -m evals.ragas_eval
"""
from __future__ import annotations

import os

os.environ.setdefault("HF_HUB_OFFLINE", "1")

from langchain_huggingface import HuggingFaceEmbeddings
from ragas import EvaluationDataset, evaluate
from ragas.embeddings import LangchainEmbeddingsWrapper
from ragas.llms import LangchainLLMWrapper
from ragas.metrics import (
    Faithfulness,
    LLMContextPrecisionWithoutReference,
    ResponseRelevancy,
)

from agents.graph import run_agent
from agents.llm import get_llm

TOPICS = ["graph neural networks"]
MAX_PAPERS = 8
MAX_CONTEXTS = 8


def build_sample(topic: str) -> dict:
    """Run the agent once and pack the review + top-N paper texts into a ragas sample."""
    final = run_agent(topic, max_papers=MAX_PAPERS)
    papers = final.get("papers") or []
    contexts: list[str] = []
    for p in papers[:MAX_CONTEXTS]:
        text = f"{p.title}. {p.abstract or ''}".strip()
        if text:
            contexts.append(text)
    return {
        "user_input": topic,
        "response": final.get("review_markdown", ""),
        "retrieved_contexts": contexts,
    }


def main() -> None:
    samples: list[dict] = []
    for topic in TOPICS:
        print(f"\n=== Building sample for topic: {topic!r} ===")
        sample = build_sample(topic)
        if not sample["response"]:
            print(f"WARNING: empty response for {topic!r}")
        if not sample["retrieved_contexts"]:
            print(f"WARNING: empty contexts for {topic!r}")
        print(f"  response chars: {len(sample['response'])}")
        print(f"  contexts:       {len(sample['retrieved_contexts'])}")
        samples.append(sample)

    dataset = EvaluationDataset.from_list(samples)
    judge = LangchainLLMWrapper(get_llm("smart", temperature=0.0))
    embeddings = LangchainEmbeddingsWrapper(
        HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
    )
    metrics = [
        Faithfulness(),
        ResponseRelevancy(),
        LLMContextPrecisionWithoutReference(),
    ]

    print("\n=== Running RAGAS evaluate ===")
    result = evaluate(
        dataset=dataset,
        metrics=metrics,
        llm=judge,
        embeddings=embeddings,
    )
    print("\n=== RAGAS scores ===")
    print(result)
    print(
        "\nNote: scores are judged by a free-tier LLM (Groq llama-3.3-70b-versatile "
        "primary, Gemini flash fallback) — read as directional signal, not "
        "authoritative ground truth."
    )


if __name__ == "__main__":
    main()
