"""Smoke test for the Phase 4 CHUNK 1 agent skeleton."""
from agents.graph import run_agent

final = run_agent("graph neural networks")

print("Keys:", sorted(final.keys()))
print("iteration:", final["iteration"])
print("papers:", final["papers"])
print("review_markdown:")
print(final["review_markdown"])
