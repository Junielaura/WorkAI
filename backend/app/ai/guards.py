from __future__ import annotations

import hashlib
import json
import threading
import time
from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

from app.core.config import settings
from app.core.errors import ConcurrencyLimitError, RateLimitExceededError

# Process-local guard state. In a multi-worker deployment this still limits each
# worker; Redis/Celery concurrency settings provide the cluster-level ceiling.
_lock = threading.RLock()
_rate_buckets: dict[str, deque[float]] = {}
_active_by_key: dict[str, int] = {}
_active_global: dict[str, int] = {}


@dataclass
class _CacheEntry:
    expires_at: float
    value: Any


_cache: dict[str, _CacheEntry] = {}


def reset_guards() -> None:
    """Clear guard state. Intended for tests and worker shutdown."""
    with _lock:
        _rate_buckets.clear()
        _active_by_key.clear()
        _active_global.clear()
        _cache.clear()


def enforce_ai_rate_limit(key: str, *, operation: str = "") -> None:
    limit = settings.AI_RATE_LIMIT_PER_MINUTE
    if limit <= 0:
        return
    now = time.monotonic()
    with _lock:
        bucket = _rate_buckets.setdefault(key, deque())
        while bucket and bucket[0] <= now - 60.0:
            bucket.popleft()
        if len(bucket) >= limit:
            raise RateLimitExceededError(
                "Trop de requêtes IA. Réessayez dans une minute.",
                details={"operation": operation or "ai", "limit_per_minute": limit},
            )
        bucket.append(now)


def _acquire_slot(
    *,
    namespace: str,
    key: str,
    key_limit: int,
    global_limit: int,
) -> None:
    composite = f"{namespace}:{key}"
    with _lock:
        if key_limit > 0 and _active_by_key.get(composite, 0) >= key_limit:
            raise ConcurrencyLimitError(
                "Trop de tâches IA simultanées pour cette organisation."
            )
        if global_limit > 0 and _active_global.get(namespace, 0) >= global_limit:
            raise ConcurrencyLimitError(
                "Trop de tâches IA simultanées sur la plateforme. Réessayez plus tard."
            )
        _active_by_key[composite] = _active_by_key.get(composite, 0) + 1
        _active_global[namespace] = _active_global.get(namespace, 0) + 1


def _release_slot(*, namespace: str, key: str) -> None:
    composite = f"{namespace}:{key}"
    with _lock:
        current = _active_by_key.get(composite, 0)
        if current <= 1:
            _active_by_key.pop(composite, None)
        else:
            _active_by_key[composite] = current - 1
        total = _active_global.get(namespace, 0)
        if total <= 1:
            _active_global.pop(namespace, None)
        else:
            _active_global[namespace] = total - 1


@contextmanager
def ai_task_slot(key: str) -> Iterator[None]:
    """Bound simultaneous AI calls per organisation and globally."""
    _acquire_slot(
        namespace="ai",
        key=key,
        key_limit=settings.AI_MAX_CONCURRENT_TASKS_PER_ORG,
        global_limit=settings.AI_MAX_CONCURRENT_TASKS_GLOBAL,
    )
    try:
        yield
    finally:
        _release_slot(namespace="ai", key=key)


@contextmanager
def document_processing_slot(key: str) -> Iterator[None]:
    """Bound simultaneous document processing tasks (inline and Celery)."""
    limit = settings.DOCUMENT_PROCESSING_MAX_CONCURRENT
    _acquire_slot(
        namespace="documents",
        key=key,
        key_limit=limit,
        global_limit=limit,
    )
    try:
        yield
    finally:
        _release_slot(namespace="documents", key=key)


def build_cache_key(*parts: Any) -> str:
    payload = json.dumps(parts, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def cache_get(key: str) -> Any | None:
    if not settings.AI_CACHE_ENABLED or settings.AI_CACHE_TTL_SECONDS <= 0:
        return None
    now = time.monotonic()
    with _lock:
        entry = _cache.get(key)
        if entry is None:
            return None
        if entry.expires_at <= now:
            _cache.pop(key, None)
            return None
        return entry.value


def cache_set(key: str, value: Any) -> None:
    if not settings.AI_CACHE_ENABLED or settings.AI_CACHE_TTL_SECONDS <= 0:
        return
    max_entries = settings.AI_CACHE_MAX_ENTRIES
    if max_entries <= 0:
        return
    now = time.monotonic()
    with _lock:
        expired = [cache_key for cache_key, entry in _cache.items() if entry.expires_at <= now]
        for cache_key in expired:
            _cache.pop(cache_key, None)
        while len(_cache) >= max_entries:
            oldest = min(_cache, key=lambda cache_key: _cache[cache_key].expires_at)
            _cache.pop(oldest, None)
        _cache[key] = _CacheEntry(
            expires_at=now + settings.AI_CACHE_TTL_SECONDS,
            value=value,
        )


def resolve_task_model(task: str | None) -> str:
    """Resolve a configured model for a task, falling back to the default model.

    Exact matches win, then progressively shorter dotted prefixes:
    ``cv.suggest.cover_letter`` -> ``cv.suggest`` -> ``cv`` -> default.
    """
    if not task:
        return settings.LLM_MODEL
    models = settings.AI_TASK_MODELS or {}
    candidate = task
    while candidate:
        if candidate in models:
            return models[candidate]
        if "." not in candidate:
            break
        candidate = candidate.rsplit(".", 1)[0]
    return settings.LLM_MODEL
