"""Client smoke test for the SSE /api/review/stream endpoint."""
import httpx


with httpx.stream(
    "GET",
    "http://127.0.0.1:8000/api/review/stream",
    params={"topic": "graph neural networks", "max_papers": 10},
    timeout=None,
) as r:
    r.raise_for_status()
    for line in r.iter_lines():
        if line:
            print(line, flush=True)
