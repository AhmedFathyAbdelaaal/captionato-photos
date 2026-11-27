"""Failure-counting rate limiter for password guesses (gallery unlock).

In-memory and per-process, which matches the deployment (one uvicorn worker
behind Coolify's proxy). A restart forgets the counters; that's acceptable for
slowing down guessing, and it keeps the feature free of extra infrastructure.
"""
import math
import threading
import time
from collections import deque

from fastapi import Request

from .config import settings


class FailureLimiter:
    """Allows at most `max_failures` failures per key inside a sliding window.
    Only failures count, so a visitor who gets it right is never slowed down."""

    def __init__(self, max_failures: int, window_seconds: int):
        self.max_failures = max_failures
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _prune(self, key: str, now: float) -> deque[float] | None:
        hits = self._hits.get(key)
        if hits is None:
            return None
        while hits and hits[0] <= now - self.window:
            hits.popleft()
        if not hits:
            del self._hits[key]
            return None
        return hits

    def retry_after(self, key: str) -> int:
        """Seconds until `key` may try again; 0 when it's allowed now."""
        now = time.monotonic()
        with self._lock:
            hits = self._prune(key, now)
            if hits is None or len(hits) < self.max_failures:
                return 0
            return max(1, math.ceil(hits[0] + self.window - now))

    def fail(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            self._prune(key, now)
            self._hits.setdefault(key, deque()).append(now)
            # Keep memory bounded if someone sprays many keys (IPs/galleries).
            if len(self._hits) > 10_000:
                for k in list(self._hits):
                    self._prune(k, now)

    def reset(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)


_window = settings.GALLERY_UNLOCK_WINDOW_MINUTES * 60
# Per visitor + gallery, and per visitor across every gallery (so one client
# can't spread guesses over many slugs).
gallery_unlock_limiter = FailureLimiter(settings.GALLERY_UNLOCK_MAX_FAILURES, _window)
gallery_unlock_global_limiter = FailureLimiter(
    settings.GALLERY_UNLOCK_MAX_FAILURES_GLOBAL, _window
)


def client_ip(request: Request) -> str:
    """The caller's IP. Behind Coolify's proxy the TCP peer is the proxy, so use
    the X-Forwarded-For entry the proxy appended (the rightmost one, counting
    TRUSTED_PROXY_HOPS from the end). Entries further left are client-supplied
    and could be spoofed to dodge the limiter, so they're ignored."""
    hops = settings.TRUSTED_PROXY_HOPS
    xff = request.headers.get("x-forwarded-for")
    if hops > 0 and xff:
        parts = [p.strip() for p in xff.split(",") if p.strip()]
        if parts:
            return parts[-min(hops, len(parts))]
    return request.client.host if request.client else "unknown"
