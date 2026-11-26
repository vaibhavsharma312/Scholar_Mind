# ScholarMind

An agentic literature-review assistant for academic papers.

## What it does

ScholarMind fetches papers from Google Scholar (via SerpAPI), embeds them into a local vector store, and serves them through a hybrid dense + keyword retrieval pipeline with a cross-encoder reranker. Nine tools are exposed over MCP so any MCP-aware client (Claude Desktop, Claude Code, or the bundled React UI) can search, cite, cluster, and export papers. On top of the tools sits a LangGraph agent that plans sub-queries, gathers papers, drafts a markdown literature review, and runs a self-critique loop that can refine with follow-up searches before finalising.

## Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│ Frontend  React + D3  (nginx :80, proxies /api /mcp /health -> api)  │
├──────────────────────────────────────────────────────────────────────┤
│ FastAPI :8000                                                        │
│   /health · /api/search · /api/citations                             │
│   /api/review · /api/review/stream (SSE)  · /mcp (FastMCP mount)     │
├───────────────────────────────┬──────────────────────────────────────┤
│ LangGraph agent               │ MCP server (9 tools)                 │
│   init → decompose → fetch    │   search / semantic_search           │
│   → dedup → cluster → draft   │   get_paper_details / _related_...   │
│   → critic ─┬─ refine ↺ fetch │   get_citations / get_author_profile │
│             └─ finalize       │   bulk_export / generate_lit_review  │
├───────────────────────────────┴──────────────────────────────────────┤
│ Retrieval  hybrid (dense from Qdrant + BM25) → RRF → cross-encoder   │
├──────────────────────────────────────────────────────────────────────┤
│ Ingestion  SerpAPI → Redis cache → sentence-transformers embed       │
│            → Qdrant upsert (deterministic UUID from scholar_id)      │
└──────────────────────────────────────────────────────────────────────┘
```

- **Ingestion** — `search_papers` calls SerpAPI (Redis-cached), embeds `title + abstract` with `sentence-transformers/all-MiniLM-L6-v2`, and upserts into the `scholar_papers` Qdrant collection. Point IDs are deterministic (`uuid5(NAMESPACE_URL, scholar_id)`), so re-ingesting the same paper overwrites — dedup for free.
- **Retrieval** — `rag_pipeline.retrieval.search()`: dense vector search + BM25 keyword search, fused with Reciprocal Rank Fusion (k=60), then reranked by `cross-encoder/ms-marco-MiniLM-L-6-v2`.
- **MCP server** — FastMCP instance in `mcp_server/server.py`; tools live under `mcp_server/tools/`. Runs stdio (for Claude clients) or streamable-HTTP (mounted at `/mcp` inside FastAPI).
- **LangGraph agent** — `agents/graph.py` wires nodes from `agents/nodes.py`: `START → init → decompose → fetch → dedup → cluster → draft → critic → {refine → fetch | finalize} → END`. The critic identifies at most 3 gaps; the refine loop fires up to `max_agent_iterations` times (default 2) before finalising.
- **HTTP / streaming** — `api/app.py` exposes REST endpoints and Server-Sent Events for live agent progress at `/api/review/stream`.
- **Frontend** — Vite + React + D3 (search view, streaming review view, D3 force-directed citation graph). Behind an nginx reverse proxy in production; talks same-origin.

## Tech stack

Python 3.12 · FastMCP · Qdrant · Redis · sentence-transformers (dense + cross-encoder) · rank-bm25 · LangGraph · LangChain · FastAPI + sse-starlette · React (Vite) · D3 · Docker Compose · Nginx.

**LLMs:** Groq `llama-3.3-70b-versatile` / `llama-3.1-8b-instant` as primary, Gemini `gemini-flash-latest` as fallback (see `agents/llm.py`).

## Quick start

```bash
git clone <your-fork>
cd ScholarMind

cp .env.example .env
# then fill in SERPAPI_KEY, GROQ_API_KEY, GEMINI_API_KEY

docker compose up --build
# → open http://localhost:3000
```

Requirements: Docker Desktop must be running. First search is slow — the sentence-transformer and cross-encoder models download from Hugging Face on the first request into the running container (subsequent requests hit the local cache).

## The 9 MCP tools

| Tool | What it does | Source |
| --- | --- | --- |
| `ping` | Health check — returns `"pong"`. | local |
| `search_papers` | Search Google Scholar for a query, ingest results into the vector store, return the papers. | **SerpAPI** |
| `semantic_search` | Hybrid + reranked search over papers already in Qdrant. | local |
| `get_paper_details` | Full stored metadata for one paper by `scholar_id`. | local |
| `get_related_papers` | Semantically similar papers to a stored paper or free text. | local |
| `get_citations` | Papers that cite a given paper. | **SerpAPI** |
| `get_author_profile` | Affiliation, h-index, i10-index, total citations, top papers for an author. | **SerpAPI** |
| `bulk_export` | Export a set of stored papers as BibTeX / JSON / CSV. | local |
| `generate_literature_review` | Full LangGraph agent — plans sub-queries, fetches, clusters, drafts, critiques, and refines. | **SerpAPI + LLMs** |

## Using it with an AI client

The MCP server speaks stdio, so Claude Desktop and Claude Code can launch it directly and call the tools. One-liner for Claude Code:

```bash
claude mcp add scholarmind -- <path-to-venv-python> -m mcp_server.main
```

For Claude Desktop, add a matching `command` entry to `claude_desktop_config.json` under `mcpServers`.

## Evaluation

**Retrieval** — 3-query hand-labeled gold set (`evals/gold_set.py`), k = 5:

| Metric | Score | Notes |
| --- | --- | --- |
| mean Recall@5 | **0.83** | Primary signal — most relevant papers are inside the top-5. |
| MRR | **0.53** | First relevant hit is around rank 2 on average. |
| mean Precision@5 | 0.27 | Capped by gold-set size (1–2 relevant per query out of 5 slots); near the ceiling given the set. Read Recall/MRR instead. |

Run: `python -m evals.retrieval_eval`.

**Generation** — RAGAS scored on one full agent run (`evals/ragas_eval.py`), judged by the same free-tier LLM the agent uses — treat as **directional**, not authoritative:

| Metric | Score |
| --- | --- |
| Faithfulness | **0.48** |
| Answer relevancy | **0.74** |
| Context precision (reference-free) | **0.87** |

Run: `python -m evals.ragas_eval`.

## Known limitations & findings

- **RRF fusion under paraphrase.** For the query *"expressive power of graph neural networks"*, the canonical paper — Xu et al. 2018, *"How powerful are graph neural networks?"* — ranks 1st in dense-only retrieval but falls outside the top 20 after hybrid RRF fusion. BM25 finds no lexical overlap between the query and the title, and RRF's equal rank-weighting lets the sparse leg effectively veto the semantic match. This is the largest single source of missed-relevant hits in the current eval.
- **Low faithfulness (0.48).** SerpAPI returns truncated abstracts (a couple of sentences with ellipses), so the drafter often supplements from model priors. The claims tend to be true about the field, but the RAGAS judge — correctly — flags them as not directly grounded in the supplied contexts.
- **No authentication.** The API assumes a single trusted user on `localhost`. Not hardened for multi-tenant hosting.
- **Small, self-labelled gold set.** Three queries with 1–2 relevant IDs each. Enough for regression, not a benchmark.
- **Free-tier LLM judge.** RAGAS scores are computed by the same Groq model the agent uses, so treat absolute numbers as noisy. Trends between runs are more informative than the level.

## Possible next steps

- **Weight RRF toward the dense leg**, or guarantee that each leg's top-k always enters the fusion pool — that alone should recover the Xu-et-al miss above.
- **Richer paper context** — fetch full text (or at least full abstracts) instead of the SerpAPI snippet, so the drafter has grounded material to cite. Expected to lift faithfulness meaningfully.
- **Auth + a job queue** (Redis-backed) so `/api/review/stream` can survive multiple concurrent users and long agent runs can be resumed.
- **Larger gold set** with domain-diverse queries, ideally labelled by two people so agreement can be measured.
