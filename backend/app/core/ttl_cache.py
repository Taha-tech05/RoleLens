"""Tiny thread-safe TTL cache for slow, read-only report endpoints.

The database can be remote (Supabase), where every query costs a network round trip, so the evaluation summary
(about twenty queries) took ~8 s. Results are reused for a short time; the key includes the active database engine so
tests and scripts that switch databases never see another database's data.
"""
from __future__ import annotations

import functools
import threading
import time
from typing import Any, Callable

_LOCK = threading.Lock()
_STORE: dict[tuple, tuple[float, Any]] = {}


def ttl_cached(seconds: float) -> Callable:
    def deco(fn: Callable) -> Callable:
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            from app.database.connection import get_engine
            key = (fn.__module__, fn.__qualname__, id(get_engine()), args, tuple(sorted(kwargs.items())))
            now = time.monotonic()
            with _LOCK:
                hit = _STORE.get(key)
                if hit and now - hit[0] < seconds:
                    return hit[1]
            value = fn(*args, **kwargs)
            with _LOCK:
                _STORE[key] = (time.monotonic(), value)
            return value
        wrapper.cache_clear = clear_cache  # type: ignore[attr-defined]
        return wrapper
    return deco


def clear_cache() -> None:
    with _LOCK:
        _STORE.clear()
