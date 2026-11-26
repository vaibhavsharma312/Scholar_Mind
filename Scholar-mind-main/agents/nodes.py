"""
Phase 4 pipeline nodes: decompose -> fetch -> dedup -> cluster -> draft.

Every LLM node uses _text() to normalise the response (Groq returns str content,
Gemini returns a list of content-block dicts) and _parse_json() to tolerate
fenced or noisy JSON. Nodes never raise on LLM/parse failure — they fall back
to a deterministic default so the graph always completes.
"""
from __future__ import annotations

import json
import logging
import re

from agents.llm import get_llm
from agents.state import ResearchState
from mcp_server import services
from mcp_server.config import settings
from mcp_server.models import Paper

logger = logging.getLogger(__name__)


def _text(resp) -> str:
    """Extract plain text from an LLM response.

    Groq returns .content as a str; Gemini returns a list of content-block dicts
    like [{'type': 'text', 'text': '...', 'extras': {...}}]. Handle both.
    """
    content = getattr(resp, "content", resp)
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, dict) and isinstance(block.get("text"), str):
                parts.append(block["text"])
            elif isinstance(block, str):
                parts.append(block)
        return "".join(parts)
    return str(content)


def _parse_json(text: str):
    """Best-effort JSON parse: strip ``` fences, try full parse, then first bracketed substring."""
    if not text:
        return None
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass
    for opener, closer in (("[", "]"), ("{", "}")):
        start = cleaned.find(opener)
        end = cleaned.rfind(closer)
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError:
                continue
    return None


def decompose_node(state: ResearchState) -> dict:
    """Split the topic into 3-5 focused sub-queries for the retrieval step."""
    topic = state.get("topic", "")
    logger.info("decompose: topic=%r", topic)
    prompt = (
        f'Decompose the research topic "{topic}" into 3 to 5 focused sub-queries '
        "suitable for a literature search on Google Scholar. Return ONLY a JSON "
        'array of strings, no prose. Example: ["query one", "query two"].'
    )
    try:
        resp = get_llm("fast").invoke(prompt)
        parsed = _parse_json(_text(resp))
    except Exception as exc:
        logger.warning("decompose: LLM call failed: %s", exc)
        parsed = None
    if isinstance(parsed, list) and parsed and all(isinstance(s, str) for s in parsed):
        sub_queries = [s.strip() for s in parsed if s.strip()][:5]
    else:
        logger.warning("decompose: parse failed; using topic as sole sub-query")
        sub_queries = [topic]
    logger.info("decompose: %d sub-queries", len(sub_queries))
    return {"sub_queries": sub_queries}


def fetch_node(state: ResearchState) -> dict:
    """Run each sub-query through services.search_papers and accumulate the papers."""
    sub_queries = state.get("sub_queries") or [state.get("topic", "")]
    max_papers = state.get("max_papers") or 20
    per_query = max(3, max_papers // max(len(sub_queries), 1))
    collected: list[Paper] = list(state.get("papers") or [])
    logger.info("fetch: %d sub-queries, %d per query", len(sub_queries), per_query)
    for q in sub_queries:
        try:
            papers = services.search_papers(q, max_results=per_query)
            collected.extend(papers)
            logger.info("fetch: %r -> %d papers", q, len(papers))
        except Exception as exc:
            logger.warning("fetch: sub-query %r failed: %s", q, exc)
    return {"papers": collected}


def dedup_node(state: ResearchState) -> dict:
    """Collapse duplicate papers by scholar_id (keeps first-seen)."""
    papers = state.get("papers") or []
    unique: dict[str, Paper] = {}
    for p in papers:
        unique.setdefault(p.scholar_id, p)
    logger.info("dedup: %d -> %d papers", len(papers), len(unique))
    return {"papers": list(unique.values())}


def cluster_node(state: ResearchState) -> dict:
    """Ask the smart LLM to group papers into 2-4 thematic clusters."""
    papers = state.get("papers") or []
    topic = state.get("topic", "")
    if not papers:
        logger.info("cluster: no papers to cluster")
        return {"clusters": []}
    listing = "\n".join(f"{i}. {p.title}" for i, p in enumerate(papers))
    prompt = (
        f'You are grouping papers on the topic "{topic}" into 2 to 4 thematic clusters.\n'
        f"Numbered paper list:\n{listing}\n\n"
        "Return ONLY a JSON array where each element is "
        '{"theme": "<short theme title>", "papers": [<indices from the list above>]}. '
        "Each paper index should appear in exactly one cluster. No prose."
    )
    try:
        resp = get_llm("smart").invoke(prompt)
        parsed = _parse_json(_text(resp))
    except Exception as exc:
        logger.warning("cluster: LLM call failed: %s", exc)
        parsed = None

    clusters: list[dict] = []
    if isinstance(parsed, list):
        for entry in parsed:
            if not isinstance(entry, dict):
                continue
            theme = entry.get("theme")
            idxs = entry.get("papers")
            if not isinstance(theme, str) or not isinstance(idxs, list):
                continue
            picked = [
                papers[i]
                for i in idxs
                if isinstance(i, int) and 0 <= i < len(papers)
            ]
            if picked:
                clusters.append({"theme": theme, "papers": picked})

    if not clusters:
        logger.warning("cluster: parse failed or empty; falling back to single cluster")
        clusters = [{"theme": topic, "papers": papers}]
    logger.info("cluster: %d cluster(s)", len(clusters))
    return {"clusters": clusters}


def draft_node(state: ResearchState) -> dict:
    """Write the review draft: intro + one ## section per cluster, citing paper titles."""
    clusters = state.get("clusters") or []
    topic = state.get("topic", "")
    if not clusters:
        logger.info("draft: no clusters; producing minimal draft")
        return {
            "draft": (
                f"# Literature review on {topic}\n\n"
                "No papers were retrieved for this topic."
            )
        }
    themes_block = "\n\n".join(
        f'Theme: {c["theme"]}\nPapers:\n' + "\n".join(f"- {p.title}" for p in c["papers"])
        for c in clusters
    )
    prompt = (
        f'Write a literature review on "{topic}" in Markdown.\n'
        "Start with a short introduction paragraph. Then add one \"## <theme>\" section "
        "per theme below, summarising the papers in that theme and citing each paper by "
        "its title in quotes. Keep total length modest. Return Markdown only — no code "
        "fences, no preamble.\n\n"
        f"{themes_block}"
    )
    try:
        resp = get_llm("smart").invoke(prompt)
        draft = _text(resp).strip()
    except Exception as exc:
        logger.warning("draft: LLM call failed: %s", exc)
        draft = ""
    if not draft:
        draft = f"# Literature review on {topic}\n\nDraft generation failed; the pipeline captured {sum(len(c['papers']) for c in clusters)} papers across {len(clusters)} cluster(s)."
    logger.info("draft: %d chars", len(draft))
    return {"draft": draft}


def critic_node(state: ResearchState) -> dict:
    """Grade the current draft and surface up to 3 concrete gaps."""
    topic = state.get("topic", "")
    draft = state.get("draft", "")
    logger.info("critic: reviewing draft (%d chars)", len(draft))
    prompt = (
        f'You are the critic for a literature review on "{topic}". '
        "Given the draft below, evaluate its coverage and identify at most 3 concrete "
        "gaps — subtopics or aspects the draft misses that would meaningfully improve it. "
        'Return ONLY JSON: {"critique": "<one paragraph>", "gaps": ["gap 1", ...]}. '
        'If the draft is already comprehensive, return "gaps": [].\n\n'
        f"Draft:\n{draft}"
    )
    try:
        resp = get_llm("smart").invoke(prompt)
        parsed = _parse_json(_text(resp))
    except Exception as exc:
        logger.warning("critic: LLM call failed: %s", exc)
        parsed = None

    critique = ""
    gaps: list[str] = []
    if isinstance(parsed, dict):
        if isinstance(parsed.get("critique"), str):
            critique = parsed["critique"].strip()
        raw_gaps = parsed.get("gaps")
        if isinstance(raw_gaps, list):
            gaps = [g.strip() for g in raw_gaps if isinstance(g, str) and g.strip()][:3]
    else:
        logger.warning("critic: parse failed; ending loop safely with no gaps")
    logger.info("critic: %d gap(s)", len(gaps))
    return {"critique": critique, "gaps": gaps}


def refine_node(state: ResearchState) -> dict:
    """Bump the iteration counter and feed critic-identified gaps back as new sub-queries."""
    iteration = state.get("iteration", 0) + 1
    gaps = state.get("gaps", []) or []
    logger.info("refine: pass %d, %d gap(s) become next sub_queries", iteration, len(gaps))
    return {"iteration": iteration, "sub_queries": gaps}


def route_after_critic(state: ResearchState) -> str:
    """Loop back to refine if gaps remain and we haven't hit the iteration cap; else finalize."""
    gaps = state.get("gaps", []) or []
    iteration = state.get("iteration", 0) or 0
    max_iter = getattr(settings, "max_agent_iterations", 2)
    return "refine" if (gaps and iteration < max_iter) else "finalize"
