"""Smoke test for Phase 4 CHUNK 2 (decompose -> fetch -> dedup -> cluster -> draft)."""
import logging

from agents.graph import run_agent

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")

final = run_agent("graph neural networks", max_papers=12)

print("\nsub_queries:", final.get("sub_queries"))
print("deduped paper count:", len(final.get("papers") or []))
print("clusters:")
for c in final.get("clusters") or []:
    print(f"  - {c.get('theme')!r} ({len(c.get('papers') or [])} papers)")
print("\nreview_markdown (first ~1500 chars):")
print((final.get("review_markdown") or "")[:1500])
