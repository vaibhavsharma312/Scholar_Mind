"""
Redis caching layer.

An @cache decorator stores a function's result in Redis so repeated calls with the
same arguments return instantly instead of re-doing the work (e.g. re-hitting SerpAPI).
Keys are deterministic SHA256 hashes of the function name + sorted arguments. Each entry
stores metadata (cached_at, hit_count) alongside the data.
"""
from __future__ import annotations

import functools
import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Callable

import redis
from pydantic import BaseModel

from mcp_server.config import settings


@functools.lru_cache(maxsize=1)
def get_redis() -> redis.Redis:
    """Connect to Redis once and reuse the connection."""
    return redis.from_url(settings.redis_url, decode_responses=True)


def _make_key(func_name: str, args: tuple, kwargs: dict) -> str:
    """Deterministic cache key: SHA256 of the function name + sorted params."""
    payload = {"func": func_name, "args": args, "kwargs": dict(sorted(kwargs.items()))}
    raw = json.dumps(payload, sort_keys=True, default=str)
    digest = hashlib.sha256(raw.encode()).hexdigest()
    return f"cache:{func_name}:{digest}"


def _serialize(value: Any) -> Any:
    """Turn the function's result into JSON-serializable form."""
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, list):
        return [_serialize(v) for v in value]
    return value


def _deserialize(data: Any, model: type[BaseModel] | None) -> Any:
    """Rebuild Pydantic objects from cached JSON, if a model type was given."""
    if model is None:
        return data
    if isinstance(data, list):
        return [model(**d) for d in data]
    return model(**data)


def cache(ttl: int = 86400, model: type[BaseModel] | None = None) -> Callable:
    """Decorator: cache a function's result in Redis for `ttl` seconds."""
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            client = get_redis()
            key = _make_key(func.__name__, args, kwargs)

            cached = client.get(key)
            if cached is not None:                        # CACHE HIT
                client.incr("cache:stats:hits")
                envelope = json.loads(cached)
                envelope["hit_count"] = envelope.get("hit_count", 0) + 1
                client.set(key, json.dumps(envelope), keepttl=True)
                return _deserialize(envelope["data"], model)

            client.incr("cache:stats:misses")             # CACHE MISS
            result = func(*args, **kwargs)
            envelope = {
                "cached_at": datetime.now(timezone.utc).isoformat(),
                "hit_count": 0,
                "data": _serialize(result),
            }
            client.setex(key, ttl, json.dumps(envelope))
            return result

        return wrapper
    return decorator


def get_cache_stats() -> dict:
    """Overall cache statistics (for the future /cache/stats endpoint)."""
    client = get_redis()
    hits = int(client.get("cache:stats:hits") or 0)
    misses = int(client.get("cache:stats:misses") or 0)
    total = hits + misses
    return {
        "hits": hits,
        "misses": misses,
        "total_requests": total,
        "hit_rate": round(hits / total, 3) if total else 0.0,
    }