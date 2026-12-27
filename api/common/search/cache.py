"""Bounded process-local response reuse and per-event-loop request sharing."""

import asyncio
from collections import Counter, OrderedDict
from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
from dataclasses import dataclass
import json
import math
import os
import sys
import threading
import time

from .errors import SearchConfigurationError


_cache_allowed = ContextVar("search_cache_allowed", default=True)


@contextmanager
def search_cache_scope(*, enabled=True):
    token = _cache_allowed.set(_cache_allowed.get() and enabled)
    try:
        yield
    finally:
        _cache_allowed.reset(token)


@dataclass(frozen=True)
class SearchCacheSettings:
    enabled: bool = True
    ttl_seconds: float = 3600
    empty_ttl_seconds: float = 60
    max_bytes: int = 64 * 1024 * 1024
    max_entries: int = 4096


def read_search_cache_settings():
    enabled = os.getenv("SEARCH_CACHE_ENABLED", "true").strip().lower()
    if enabled not in {"true", "1", "yes", "on", "false", "0", "no", "off"}:
        raise SearchConfigurationError("SEARCH_CACHE_ENABLED must be a boolean")
    try:
        settings = SearchCacheSettings(
            enabled=enabled in {"true", "1", "yes", "on"},
            ttl_seconds=float(os.getenv("SEARCH_CACHE_TTL_SECONDS", "3600")),
            empty_ttl_seconds=float(os.getenv("SEARCH_CACHE_EMPTY_TTL_SECONDS", "60")),
            max_bytes=int(os.getenv("SEARCH_CACHE_MAX_BYTES", str(64 * 1024 * 1024))),
            max_entries=int(os.getenv("SEARCH_CACHE_MAX_ENTRIES", "4096")),
        )
    except (ValueError, OverflowError) as exc:
        raise SearchConfigurationError("Invalid search cache settings") from exc
    if (not math.isfinite(settings.ttl_seconds) or not 0 < settings.ttl_seconds <= 86400
            or not math.isfinite(settings.empty_ttl_seconds)
            or not 0 <= settings.empty_ttl_seconds <= settings.ttl_seconds
            or settings.max_bytes <= 0 or settings.max_entries <= 0):
        raise SearchConfigurationError("Cache TTL must be <=24h, empty TTL <= result TTL, and limits positive")
    return settings


@dataclass
class _Entry:
    payload: bytes
    expires_at: float
    size: int


@dataclass
class _Flight:
    task: asyncio.Task
    waiters: int = 0


class MemorySearchCache:
    def __init__(self, *, clock=time.monotonic):
        self.clock = clock
        self.entries = OrderedDict()
        self.flights = {}
        self.bytes_used = 0
        self.counters = Counter()
        self._settings = None
        self._lock = threading.RLock()

    def _remove(self, key):
        self.bytes_used -= self.entries.pop(key).size

    def _expire(self):
        now = self.clock()
        for key in list(self.entries):
            if self.entries[key].expires_at <= now:
                self._remove(key)
                self.counters["expired"] += 1

    def stats(self):
        with self._lock:
            self._expire()
            return {**self.counters, "entries": len(self.entries),
                    "bytes_used": self.bytes_used, "inflight": len(self.flights)}

    async def get_or_load(self, key, loader, settings):
        """Return a fresh JSON copy and HIT/MISS/SHARED/BYPASS provenance."""
        if not settings.enabled or not _cache_allowed.get():
            with self._lock:
                self.counters["bypass"] += 1
            return await loader(), "BYPASS"
        loop = asyncio.get_running_loop()
        flight_key = (loop, key, settings)
        with self._lock:
            if self._settings != settings:
                self.entries.clear()
                self.bytes_used = 0
                self._settings = settings
            self._expire()
            entry = self.entries.get(key)
            if entry is not None:
                self.entries.move_to_end(key)
                self.counters["hit"] += 1
                return json.loads(entry.payload), "HIT"
            flight = self.flights.get(flight_key)
            status = "SHARED" if flight else "MISS"
            self.counters[status.lower()] += 1
            if flight is None:
                async def load():
                    value = await loader()
                    completed_at = self.clock()
                    try:
                        payload = json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")
                    except (TypeError, ValueError):
                        with self._lock:
                            self.counters["not_stored"] += 1
                        return value
                    ttl = settings.ttl_seconds if value.get("results") else settings.empty_ttl_seconds
                    size = sys.getsizeof(payload) + sys.getsizeof(key) + 256
                    with self._lock:
                        if ttl > 0 and size <= settings.max_bytes and self._settings == settings:
                            self._expire()
                            if key in self.entries:
                                self._remove(key)
                            while self.entries and (self.bytes_used + size > settings.max_bytes
                                    or len(self.entries) >= settings.max_entries):
                                self._remove(next(iter(self.entries)))
                                self.counters["evicted"] += 1
                            self.entries[key] = _Entry(payload, completed_at + ttl, size)
                            self.bytes_used += size
                            self.counters["stored"] += 1
                        else:
                            self.counters["not_stored"] += 1
                    return payload
                flight = _Flight(loop.create_task(load()))
                self.flights[flight_key] = flight
                def completed(task):
                    # Observe exceptions even if all callers have disconnected.
                    if not task.cancelled():
                        task.exception()
                    with self._lock:
                        if self.flights.get(flight_key) is flight:
                            self.flights.pop(flight_key, None)
                flight.task.add_done_callback(completed)
            flight.waiters += 1
        try:
            payload = await asyncio.shield(flight.task)
            return (json.loads(payload) if isinstance(payload, bytes) else deepcopy(payload)), status
        finally:
            with self._lock:
                flight.waiters -= 1
                if flight.waiters == 0 and not flight.task.done():
                    self.flights.pop(flight_key, None)
                    flight.task.cancel()


search_response_cache = MemorySearchCache()
