import threading
import time
from collections import deque
from typing import Annotated, Callable, Deque, Dict

from fastapi import Depends, HTTPException, Request, status

from app.api.deps import get_optional_user
from app.models.schemas.user import UserProfile

_MAX_TRACKED_KEYS = 5000

_lock = threading.Lock()
_hits: Dict[str, Deque[float]] = {}


def reset_rate_limits() -> None:
    with _lock:
        _hits.clear()


def client_ip(request: Request) -> str:
    # Cloudflare (in front of Render) overwrites cf-connecting-ip, so clients cannot forge it.
    # The peer address is only the proxy there, and would put every guest in one bucket.
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    peer = request.client.host if request.client else "unknown"
    return request.headers.get("cf-connecting-ip", "").strip() or forwarded or peer


def _seconds_until_allowed(key: str, max_requests: int, window_seconds: int) -> int:
    """Record a request and return 0, or return how long to wait if the caller is over the limit."""
    now = time.monotonic()
    with _lock:
        hits = _hits.setdefault(key, deque())
        while hits and now - hits[0] >= window_seconds:
            hits.popleft()
        if len(hits) >= max_requests:
            return int(window_seconds - (now - hits[0])) + 1
        hits.append(now)
        if len(_hits) > _MAX_TRACKED_KEYS:
            for stale in [k for k, v in _hits.items() if not v or now - v[-1] >= window_seconds]:
                del _hits[stale]
            while len(_hits) > _MAX_TRACKED_KEYS:
                del _hits[next(iter(_hits))]
    return 0


def rate_limit(scope: str, max_requests: int, window_seconds: int) -> Callable[..., None]:
    """Per-account (or per-IP for guests) limit. Held in memory, so it applies per server instance."""

    def dependency(
        request: Request,
        user: Annotated[UserProfile | None, Depends(get_optional_user)],
    ) -> None:
        caller = f"user:{user.uid}" if user else f"ip:{client_ip(request)}"
        wait = _seconds_until_allowed(f"{scope}:{caller}", max_requests, window_seconds)
        if wait:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail={"code": "RATE_LIMITED", "message": "Too many requests. Please try again in a few minutes."},
                headers={"Retry-After": str(wait)},
            )

    return dependency
