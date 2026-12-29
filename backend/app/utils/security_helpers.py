"""Shared security and safety helpers (rate limiting, CSV escaping, upload cleanup)."""
import os
import threading
import time
from collections import defaultdict
from typing import Optional
from fastapi import HTTPException, Request, status
from app.config import settings


class SlidingWindowRateLimiter:
    """Thread-safe, memory-bounded sliding-window rate limiter keyed by client IP."""

    def __init__(self, max_requests: int, window_seconds: int, max_tracked_ips: int = 10000):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.max_tracked_ips = max_tracked_ips
        self._hits: dict[str, list[float]] = defaultdict(list)
        self._lock = threading.Lock()
        self._last_prune = time.time()

    def _client_ip(self, request: Request) -> str:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    def check(self, request: Request, detail: Optional[str] = None) -> None:
        now = time.time()
        ip = self._client_ip(request)
        with self._lock:
            # Periodically prune expired keys so memory stays bounded.
            if now - self._last_prune > self.window_seconds or len(self._hits) > self.max_tracked_ips:
                stale = [
                    k for k, ts_list in self._hits.items()
                    if not ts_list or (now - ts_list[-1]) >= self.window_seconds
                ]
                for k in stale:
                    del self._hits[k]
                self._last_prune = now

            timestamps = [ts for ts in self._hits[ip] if (now - ts) < self.window_seconds]
            if len(timestamps) >= self.max_requests:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=detail or "Too many requests. Please wait a minute before trying again.",
                )
            timestamps.append(now)
            self._hits[ip] = timestamps


_CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_csv_cell(value) -> str:
    """Neutralize spreadsheet formula injection while preserving non-string types."""
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in _CSV_FORMULA_PREFIXES:
        return "'" + text
    return text


def remove_uploaded_file(file_url: Optional[str]) -> None:
    """Safely delete a file stored under /static/uploads/ if it exists on disk."""
    if not file_url or not file_url.startswith("/static/uploads/"):
        return
    filename = os.path.basename(file_url)
    if not filename:
        return
    upload_root = os.path.realpath(settings.UPLOAD_DIR)
    target = os.path.realpath(os.path.join(upload_root, filename))
    if target.startswith(upload_root + os.sep) and os.path.isfile(target):
        try:
            os.remove(target)
        except OSError:
            pass
