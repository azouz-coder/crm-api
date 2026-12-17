"""A small in-memory rate limiter for the login and password-reset endpoints.

It keeps the time of every recent attempt per key (an IP address or an
email) and refuses new attempts once a key passes its limit inside the
time window. The counters live in the memory of one process, so they reset
when the server restarts and are not shared between several replicas. For
one Railway service that is enough; with more replicas move the counters to
Redis.
"""

import os
import time
from collections import deque
from threading import Lock

from fastapi import HTTPException, Request

from app.logger import logger


def rate_limiting_enabled() -> bool:
    return os.getenv("RATE_LIMIT_ENABLED", "true").lower() != "false"


class RateLimiter:
    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._lock = Lock()
        # key -> (window_seconds, attempt times)
        self._hits: dict[str, tuple[int, deque]] = {}
        self._operations = 0

    def _recent(self, key: str, window: int, now: float) -> deque:
        stored_window, hits = self._hits.get(key, (window, deque()))
        hits = hits if stored_window == window else deque()

        while hits and hits[0] <= now - window:
            hits.popleft()

        return hits

    def _cleanup(self, now: float) -> None:
        # Keys that nobody used for a whole window are forgotten, so the
        # memory does not grow with every random email an attacker tries.
        for key in list(self._hits):
            window, hits = self._hits[key]

            if not hits or hits[-1] <= now - window:
                del self._hits[key]

    def _maybe_cleanup(self, now: float) -> None:
        self._operations += 1

        if self._operations % 500 == 0:
            self._cleanup(now)

    def retry_after(self, key: str, limit: int, window: int) -> int | None:
        """Seconds to wait if the key is over its limit, else None.

        It only looks at the counter; it does not count an attempt.
        """
        with self._lock:
            now = self._clock()
            hits = self._recent(key, window, now)

            if len(hits) < limit:
                return None

            return max(1, int(hits[0] + window - now) + 1)

    def hit(self, key: str, window: int) -> None:
        """Count one attempt."""
        with self._lock:
            now = self._clock()
            hits = self._recent(key, window, now)
            hits.append(now)
            self._hits[key] = (window, hits)
            self._maybe_cleanup(now)

    def check_and_hit(
        self, key: str, limit: int, window: int
    ) -> int | None:
        """Count an attempt unless the key is over its limit.

        Returns the seconds to wait if it is over the limit, else None.
        The check and the count happen together, so parallel requests
        cannot all slip under the limit.
        """
        with self._lock:
            now = self._clock()
            hits = self._recent(key, window, now)

            if len(hits) >= limit:
                self._hits[key] = (window, hits)
                return max(1, int(hits[0] + window - now) + 1)

            hits.append(now)
            self._hits[key] = (window, hits)
            self._maybe_cleanup(now)

            return None

    def clear(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = RateLimiter()


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _too_many(scope: str, key: str, seconds: int) -> HTTPException:
    logger.warning("Rate limit reached: %s", scope)

    return HTTPException(
        status_code=429,
        detail="Too many requests. Please try again later.",
        headers={"Retry-After": str(seconds)},
    )


def limit_attempts(scope: str, key: str, limit: int, window: int) -> None:
    """Count one attempt for the key and raise 429 if it is over the limit."""
    if not rate_limiting_enabled():
        return

    seconds = limiter.check_and_hit(f"{scope}:{key}", limit, window)

    if seconds is not None:
        raise _too_many(scope, key, seconds)


def refuse_if_blocked(scope: str, key: str, limit: int, window: int) -> None:
    """Raise 429 if the key is over its limit. Does not count an attempt."""
    if not rate_limiting_enabled():
        return

    seconds = limiter.retry_after(f"{scope}:{key}", limit, window)

    if seconds is not None:
        raise _too_many(scope, key, seconds)


def record_failure(scope: str, key: str, window: int) -> None:
    if rate_limiting_enabled():
        limiter.hit(f"{scope}:{key}", window)


def forget(scope: str, key: str) -> None:
    limiter.clear(f"{scope}:{key}")


# Limits. Login counts only the attempts that failed for one email, so
# a user who types the password right is never blocked by this limit.
LOGIN_IP_LIMIT = (20, 5 * 60)
LOGIN_FAILED_EMAIL_LIMIT = (5, 5 * 60)
FORGOT_PASSWORD_IP_LIMIT = (10, 15 * 60)
FORGOT_PASSWORD_EMAIL_LIMIT = (3, 15 * 60)
RESET_PASSWORD_IP_LIMIT = (10, 15 * 60)


def normalize_email(email: str | None) -> str:
    return (email or "").strip().lower()
