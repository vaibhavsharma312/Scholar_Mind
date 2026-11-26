# ScholarMind — Development Plan (Shareable)

This document is the execution plan for building **ScholarMind — Agentic Google Scholar MCP Server** end-to-end **exactly as specified in** `README(MCP for Google Scholar).md`.

**Goal:** Deliver the complete project (MCP + RAG + LangGraph agent + FastAPI + React/D3 + evals + Docker) **as soon as possible**, using AI coding tools (Cursor / Claude Code / Antigravity) to accelerate implementation while keeping the system coherent and testable.

---

## 1) Definition of “Complete” (README Parity Checklist)

All items below must be implemented, integrated, and demoable.

### 1.1 MCP Server (FastMCP)
- **Transports**: stdio (Claude Desktop) + SSE (HTTP clients)
- **Typed I/O**: Pydantic models for all tool inputs/outputs
- **Tool organization**: `mcp_server/tools/` (one concern per file)

### 1.2 MCP Tools (8 total)
Must match the README table:
- `search_papers`
- `get_paper_details`
- `get_citations`
- `get_author_profile`
- `get_related_papers`
- `semantic_search`
- `generate_literature_review`
- `bulk_export` (BibTeX / JSON / CSV)

### 1.3 Scraper Layer
Under `mcp_server/scraper/`:
- `scholarly` client wrapper with:
  - exponential backoff (1s/2s/4s), jitter (2–5s), retries
  - structured exceptions (`RateLimitError`, `ParseError`, `NetworkError`)
  - proxy rotation on 429/403
- `SerpAPI` fallback after 3 consecutive failures
- `proxy_manager`:
  - loads free proxies (e.g. from free-proxy-list.net)
  - health checks before adding
  - round-robin rotation
  - removes proxies after 2 failures
  - replenishes pool when healthy proxies < 5

### 1.4 Cache Layer (Redis)
Under `mcp_server/cache/redis_cache.py`:
- decorator-based caching `@cache(ttl=86400)`
- deterministic cache keys: SHA256(function_name + sorted params)
- JSON-serialized value with metadata (cached_at, hit_count, data)
- cache stats exposed in FastAPI (`/cache/stats`)

### 1.5 RAG Pipeline (Qdrant)
Under `rag_pipeline/`:
- **Ingestion**: chunk + embed + dedupe + upsert into Qdrant collection `scholar_papers`
  - Chunking: title+abstract always; optional PDF text chunks
  - 512 token chunks, 50 overlap
  - Embeddings: `sentence-transformers/all-MiniLM-L6-v2` (384d)
  - Dedup by `scholar_id`
- **Retrieval**: hybrid search
  - Dense search (Qdrant cosine similarity)
  - Sparse search (BM25)
  - RRF fusion (top 20 candidates)
- **Reranker**: cross-encoder reranking
  - `cross-encoder/ms-marco-MiniLM-L-6-v2`
  - rerank 20 candidates → return top 5

### 1.6 Agentic AI System (LangGraph)
Under `agents/`:
- Shared state schema `ResearchState` (as described in README)
- 8 nodes (all implemented):
  1) `query_decomposer`
  2) `parallel_fetcher` (asyncio, concurrent tool calls)
  3) `deduplicator`
  4) `semantic_clusterer` (K-means on embeddings + LLM cluster labels)
  5) `draft_writer`
  6) `critic` (reflection: gaps, contradictions, shallow sections)
  7) `gap_fetcher` (conditional loop)
  8) `final_synthesizer`
- Conditional edges:
  - if `gaps_identified` non-empty and `iteration < 2` → loop via `gap_fetcher`
  - else → finalize
- Output: structured Markdown literature review (intro, thematic sections, open problems, references)

### 1.7 FastAPI HTTP Layer
Under `api/server.py`:
- `POST /search` → `search_papers`
- `POST /author` → `get_author_profile`
- `POST /review` → `generate_literature_review` (**SSE streaming progress**)
- `GET /semantic` → `semantic_search`
- `GET /cache/stats`
- `GET /health`

### 1.8 React Frontend + D3
Under `frontend/`:
- `SearchPanel.jsx`
  - search UI, year range + sort, result cards
- `CitationGraph.jsx` (D3 force-directed graph)
  - node size = citation count
  - edge = citation relationship
  - hover tooltip shows abstract
  - click expands graph by fetching citations
  - color-coded by year gradient (blue → orange older→newer)

### 1.9 Evaluation Suite
Under `evals/`:
- `retrieval_eval.py` (RAGAS metrics)
  - Context Precision, Context Recall, Faithfulness, Answer Relevancy
  - golden dataset of **20** hand-labeled queries
- `agent_eval.py` (10 tasks)
  - Coverage, Coherence (LLM judge 1–5), Gap Detection Accuracy

### 1.10 Dockerization
- `docker-compose.yml` starts:
  - MCP server (stdio + SSE)
  - Qdrant
  - Redis
  - FastAPI
  - Frontend (served via nginx or dev server, per chosen setup)
- Persistent Qdrant volume (data must survive restart)
- `.env.example` includes all required variables from README

---

## 2) Constraints & Assumptions

### Non-negotiables
- Must match README architecture and features (no scope cuts).
- Must be runnable locally via Docker Compose.
- Must support both MCP clients (Claude Desktop) and standard HTTP clients.

### Expected friction points (plan accounts for them)
- Google Scholar blocking / rate limiting (mitigated by cache + proxy + SerpAPI fallback).
- Model downloads and runtime (mitigated by prefetching models in Docker build).
- LLM cost/latency (mitigated by max results caps and bounded reflection loops).

---

## 3) Recommended Repo Layout (Target)

```
ScholarMind/
├── mcp_server/
│   ├── main.py
│   ├── tools/
│   ├── scraper/
│   └── cache/
├── rag_pipeline/
├── agents/
├── api/
├── frontend/
├── evals/
├── docker-compose.yml
├── Dockerfile(s)
├── .env.example
└── requirements.txt
```

---

## 4) Execution Strategy (AI-Accelerated)

### 4.1 “Contract-first” approach (mandatory)
Before parallelizing, lock these shared contracts:
- `Paper` schema + canonical fields (`title`, `authors`, `year`, `citation_count`, `url`, `scholar_id`, `abstract`, etc.)
- Tool request/response models for all 8 tools
- Qdrant payload schema (must align with ingestion + retrieval + clustering)

**Rule:** All AI sessions must reference the same model files. If the schema changes, update it once and regenerate affected code.

### 4.2 Parallel tracks (run concurrently using AI tools)
Run these tracks in parallel after contracts are locked:
- **Track A**: Scraper + proxy manager + SerpAPI fallback
- **Track B**: Redis cache layer + cache stats endpoint
- **Track C**: RAG ingestion + Qdrant schema
- **Track D**: Hybrid retrieval (dense+BM25+RRF) + cross-encoder reranker
- **Track E**: MCP server + 8 tools (thin wrappers around track A/B/C/D + agent)
- **Track F**: LangGraph agent (8 nodes + conditional loop)
- **Track G**: FastAPI + SSE streaming
- **Track H**: Frontend (SearchPanel + D3 CitationGraph)
- **Track I**: Evals (RAGAS + agent eval) + golden datasets
- **Track J**: Docker (compose wiring + images + env)

### 4.3 Integration rhythm (prevents AI divergence)
- Integrate every **4–6 hours** (merge, run gates, fix mismatches).
- No “stubs” are merged unless a dependent track is blocked; stubs must be replaced within the next integration window.

---

## 5) Timeline (Flexible, but Fast)

This is a flexible timeline; actual duration depends on team size and how aggressively AI tools are used in parallel.

### 5.1 Typical durations
- **Solo + heavy AI usage**: ~**5–7 focused days**
- **2 devs + AI parallelism**: ~**3–5 days**
- **Part-time solo**: ~**8–10 days**

### 5.2 Phase plan (with gates)

#### Phase 0 — Setup + Contracts (0.5 day)
**Deliverables**
- `requirements.txt`, `.env.example`, base folder structure
- Docker Compose services for Qdrant + Redis
- Shared Pydantic models (tool I/O, Paper schema)

**Gate G0**
- `docker compose up` brings up Qdrant and Redis successfully.

#### Phase 1 — Scrape + Cache + Ingest (1–1.5 days)
**Deliverables**
- Scholarly wrapper + SerpAPI fallback + proxy manager
- Redis caching decorator + stats support
- Ingestion into Qdrant collection `scholar_papers`

**Gate G1**
- Repeating `search_papers` calls show cache hits (observable in stats).
- Qdrant contains ingested papers with expected payload fields.

#### Phase 2 — Hybrid Retrieval + Reranking (1 day)
**Deliverables**
- Dense + BM25 + RRF fusion (top-20)
- Cross-encoder rerank to top-5

**Gate G2**
- For 3 benchmark queries, hybrid+rerkank results look better than dense-only by manual spot-check.

#### Phase 3 — MCP Tools + Server (1–1.5 days)
**Deliverables**
- MCP server (stdio + SSE)
- All 8 tools implemented and returning typed data

**Gate G3**
- Each tool can be invoked and returns valid, structured output.

#### Phase 4 — LangGraph Agent (1.5–2 days)
**Deliverables**
- All 8 nodes + conditional reflection loop (max 2 iterations)
- `generate_literature_review` integrated as MCP tool and FastAPI route

**Gate G4**
- End-to-end review generated for a topic with at least one reflection iteration when gaps exist.

#### Phase 5 — FastAPI + SSE (0.5–1 day)
**Deliverables**
- All endpoints from README
- `/review` streams node progress with SSE

**Gate G5**
- `curl`/browser receives streaming progress events for `/review`.

#### Phase 6 — Frontend (1–1.5 days)
**Deliverables**
- Search UI and results
- D3 citation graph with hover + click-to-expand

**Gate G6**
- User flow: search → open graph → expand citations successfully.

#### Phase 7 — Evaluation Suite (0.5–1 day)
**Deliverables**
- RAGAS metrics with golden dataset of 20 queries
- Agent eval with 10 tasks + metrics outputs

**Gate G7**
- Both eval scripts run to completion and output scores.

#### Phase 8 — Docker Hardening + Demo (0.5–1 day)
**Deliverables**
- Full Docker Compose starts MCP + API + frontend + Qdrant + Redis
- README Quick Start verified end-to-end

**Gate G8**
- Fresh run: `docker-compose up -d` → frontend works, review streams, tools work.

---

## 6) Engineering Standards (to keep AI-generated code consistent)

### Code quality rules
- No duplicated schemas across modules; import shared models.
- Keep tool functions thin: validation + orchestration; heavy logic lives in `scraper/`, `rag_pipeline/`, `agents/`.
- Every network call uses timeouts and structured error handling.
- Use structured logging (JSON or consistent format) with request/tool IDs.

### Performance rules
- Use asyncio for concurrent fetching (`parallel_fetcher`, multi-query search).
- Cache aggressively (Redis) to reduce Scholar hits.
- Only cross-encode rerank a small candidate set (20).

### Security rules
- Never commit `.env` or API keys.
- Keep `.env.example` up-to-date.
- Validate user inputs (year range bounds, max_results caps).

---

## 7) Risk Register & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Scholar blocks (403/429) | High | proxy rotation + backoff + SerpAPI fallback + caching |
| Slow ingestion/embedding | Medium | batch embeddings; prefetch models during Docker build |
| Agent runtime too slow | Medium | parallel fetcher; cap `max_papers`; reflection capped at 2 |
| Hybrid retrieval mismatch | Medium | locked payload schema; integration gates; unit tests for RRF |
| D3 graph complexity | Medium | build incrementally: render → hover → expand-on-click |

---

## 8) Demo Script (5 minutes)

1. `docker-compose up -d`
2. Open frontend at `http://localhost:3000` → run a search query
3. Show `semantic_search` results (better conceptual match than keyword)
4. Start `/review` → watch SSE progress events
5. Open citation graph → hover abstract tooltip → click expand citations
6. (Optional) Claude Desktop connects via MCP stdio and calls tools

---

## 9) Quick “Next Actions” Checklist (Start Here)

1. Create shared Pydantic models for tool I/O and `Paper`.
2. Stand up Qdrant + Redis via Docker Compose.
3. Implement scraper + cache + ingestion.
4. Implement hybrid retrieval + reranker.
5. Build MCP server + all 8 tools.
6. Build LangGraph agent + reflection loop.
7. Add FastAPI + SSE, then frontend + D3.
8. Add evals and finalize Docker + docs.

