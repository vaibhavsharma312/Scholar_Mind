"""
LangGraph pipeline for the ScholarMind research agent.

Chunk 2 wires the linear pipeline:
  START -> init -> decompose -> fetch -> dedup -> cluster -> draft -> finalize -> END
The critic/reflection loop lands in a later chunk.
"""
from __future__ import annotations

from langgraph.graph import START, END, StateGraph

from agents.nodes import (
    cluster_node,
    critic_node,
    decompose_node,
    dedup_node,
    draft_node,
    fetch_node,
    refine_node,
    route_after_critic,
)
from agents.state import ResearchState


def init_node(state: ResearchState) -> dict:
    """Reset the iteration counter so a later reflection loop can safely read it."""
    return {"iteration": 0}


def finalize_node(state: ResearchState) -> dict:
    """Promote the drafter's output to the review_markdown output field."""
    topic = state.get("topic", "")
    draft = state.get("draft") or (
        f"# Literature review on {topic}\n\n_No draft was produced._"
    )
    return {
        "review_markdown": draft,
        "papers_used": state.get("papers", []),
    }


def build_graph():
    """Assemble the linear pipeline graph."""
    builder = StateGraph(ResearchState)
    builder.add_node("init", init_node)
    builder.add_node("decompose", decompose_node)
    builder.add_node("fetch", fetch_node)
    builder.add_node("dedup", dedup_node)
    builder.add_node("cluster", cluster_node)
    builder.add_node("draft", draft_node)
    builder.add_node("critic", critic_node)
    builder.add_node("refine", refine_node)
    builder.add_node("finalize", finalize_node)
    builder.add_edge(START, "init")
    builder.add_edge("init", "decompose")
    builder.add_edge("decompose", "fetch")
    builder.add_edge("fetch", "dedup")
    builder.add_edge("dedup", "cluster")
    builder.add_edge("cluster", "draft")
    builder.add_edge("draft", "critic")
    builder.add_conditional_edges(
        "critic",
        route_after_critic,
        {"refine": "refine", "finalize": "finalize"},
    )
    builder.add_edge("refine", "fetch")
    builder.add_edge("finalize", END)
    return builder.compile()


app = build_graph()


def run_agent(
    topic: str,
    depth: str = "shallow",
    year_from: int | None = None,
    max_papers: int = 20,
) -> dict:
    """Invoke the compiled graph with an initial state and return the final state."""
    initial: dict = {
        "topic": topic,
        "depth": depth,
        "year_from": year_from,
        "max_papers": max_papers,
    }
    return app.invoke(initial)
