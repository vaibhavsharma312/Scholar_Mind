"""
FastAPI HTTP layer for ScholarMind.

Mounts the FastMCP server at /mcp so browsers and non-MCP clients can talk to
the tools over JSON-RPC/HTTP, and exposes a couple of small REST helpers for
the future UI. The FastMCP sub-app's lifespan MUST be adopted by the parent
FastAPI (`lifespan=mcp_app.lifespan`); otherwise /mcp fails with
"Task group is not initialized".
"""
from __future__ import annotations

import asyncio
import json

import anyio
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from agents.graph import app as agent_app
from agents.graph import run_agent
from mcp_server.models import Paper
from mcp_server.server import mcp
from mcp_server.tools.papers import _cached_citations
from rag_pipeline import retrieval
from rag_pipeline.ingestion import get_paper_by_id

mcp_app = mcp.http_app(path="/", stateless_http=True)

app = FastAPI(title="ScholarMind API", lifespan=mcp_app.lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/mcp", mcp_app)


class SearchRequest(BaseModel):
    query: str
    max_results: int = 5


class ReviewRequest(BaseModel):
    topic: str
    max_papers: int = 12


class ReviewResponse(BaseModel):
    topic: str
    review_markdown: str
    papers_used: list[Paper]
    iterations: int
    gaps_identified: list[str]


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/search")
def search(req: SearchRequest) -> list[Paper]:
    return retrieval.search(req.query, top_k=req.max_results)


@app.post("/api/review")
async def review(req: ReviewRequest) -> ReviewResponse:
    final = await anyio.to_thread.run_sync(
        lambda: run_agent(req.topic, max_papers=req.max_papers)
    )
    return ReviewResponse(
        topic=req.topic,
        review_markdown=final.get("review_markdown", ""),
        papers_used=final.get("papers", []),
        iterations=final.get("iteration", 0),
        gaps_identified=final.get("gaps", []),
    )


NODE_LABELS: dict[str, str] = {
    "init": "Initialising run",
    "decompose": "Breaking the topic into sub-queries",
    "fetch": "Fetching papers from Google Scholar",
    "dedup": "Removing duplicate papers",
    "cluster": "Grouping papers into themes",
    "draft": "Drafting the review",
    "critic": "Critiquing the draft",
    "refine": "Refining with follow-up sub-queries",
    "finalize": "Finalising the review",
}


@app.get("/api/review/stream")
async def review_stream(topic: str, max_papers: int = 12):
    """Stream agent progress as Server-Sent Events.

    The compiled LangGraph is synchronous, so we run agent_app.stream() in a
    worker thread and hand each node update off to the FastAPI event loop via
    loop.call_soon_threadsafe(queue.put_nowait, ...). A None sentinel closes
    the stream so the async generator can exit cleanly.
    """
    loop = asyncio.get_running_loop()
    queue: asyncio.Queue = asyncio.Queue()

    def run_and_emit() -> None:
        initial = {
            "topic": topic,
            "depth": "shallow",
            "year_from": None,
            "max_papers": max_papers,
        }
        final_state: dict = dict(initial)
        try:
            for chunk in agent_app.stream(initial, stream_mode="updates"):
                for node, update in chunk.items():
                    if update:
                        final_state.update(update)
                    event = {
                        "event": "progress",
                        "data": json.dumps(
                            {
                                "node": node,
                                "label": NODE_LABELS.get(node, node),
                                "iteration": final_state.get("iteration", 0),
                                "papers": len(final_state.get("papers", []) or []),
                            }
                        ),
                    }
                    loop.call_soon_threadsafe(queue.put_nowait, event)
            complete = {
                "event": "complete",
                "data": json.dumps(
                    {
                        "topic": topic,
                        "review_markdown": final_state.get("review_markdown", ""),
                        "iterations": final_state.get("iteration", 0),
                        "gaps_identified": final_state.get("gaps", []),
                        "papers_used": len(final_state.get("papers", []) or []),
                    }
                ),
            }
            loop.call_soon_threadsafe(queue.put_nowait, complete)
        except Exception as exc:
            err = {"event": "error", "data": json.dumps({"message": str(exc)})}
            loop.call_soon_threadsafe(queue.put_nowait, err)
        finally:
            loop.call_soon_threadsafe(queue.put_nowait, None)

    async def event_generator():
        loop.run_in_executor(None, run_and_emit)
        while True:
            item = await queue.get()
            if item is None:
                break
            yield item

    return EventSourceResponse(event_generator())


class CitationsRequest(BaseModel):
    scholar_id: str
    max_results: int = 8


@app.post("/api/citations")
async def api_citations(req: CitationsRequest) -> dict:
    """Return a small citation graph rooted at scholar_id: seed node + its citing papers."""
    seed = get_paper_by_id(req.scholar_id)
    if seed is None:
        raise HTTPException(
            status_code=404,
            detail=f"Paper '{req.scholar_id}' not found in the local store.",
        )
    citing = await anyio.to_thread.run_sync(
        lambda: _cached_citations(req.scholar_id, req.max_results)
    )
    nodes = [
        {
            "id": seed.scholar_id,
            "title": seed.title,
            "citations": seed.citation_count,
            "seed": True,
        }
    ]
    for p in citing:
        nodes.append(
            {
                "id": p.scholar_id,
                "title": p.title,
                "citations": p.citation_count,
                "seed": False,
            }
        )
    links = [{"source": p.scholar_id, "target": req.scholar_id} for p in citing]
    return {"nodes": nodes, "links": links}
