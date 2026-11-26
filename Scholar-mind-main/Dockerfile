FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        curl \
    && rm -rf /var/lib/apt/lists/*

# Install deps before copying source so pip stays cached across code changes.
# CPU-only torch is installed FIRST so the CUDA wheel (~2.5GB) isn't pulled in
# transitively when the main requirements are resolved.
COPY requirements.txt ./
RUN pip install --no-cache-dir --timeout 300 --retries 10 \
    torch --index-url https://download.pytorch.org/whl/cpu

RUN pip install --no-cache-dir --timeout 300 --retries 10 -r requirements.txt

COPY mcp_server ./mcp_server
COPY rag_pipeline ./rag_pipeline
COPY agents ./agents
COPY api ./api
COPY evals ./evals

# Retrieval models download on first request (slower first call, far more reliable build).

EXPOSE 8000
CMD ["uvicorn", "api.app:app", "--host", "0.0.0.0", "--port", "8000"]
