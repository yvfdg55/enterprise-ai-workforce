"""Redis-backed distributed rate limiting for authenticated runtime calls."""
from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass

import redis
from fastapi import HTTPException

from runtime.security import Principal


@dataclass
class RateLimiter:
    redis_url: str
    limit: int = 60
    window_seconds: int = 60

    def __post_init__(self) -> None:
        if self.limit < 1 or self.window_seconds < 1:
            raise ValueError("Rate limit and window must be positive")
        self.client = redis.Redis.from_url(self.redis_url, decode_responses=True, socket_timeout=2)

    @classmethod
    def from_environment(cls) -> "RateLimiter":
        redis_url = os.environ.get("EAW_REDIS_URL", os.environ.get("REDIS_URL", "")).strip()
        if not redis_url:
            raise RuntimeError("EAW_REDIS_URL is required when rate limiting is enabled")
        try:
            limit = int(os.environ.get("EAW_RATE_LIMIT_PER_MINUTE", "60"))
        except ValueError as exc:
            raise RuntimeError("EAW_RATE_LIMIT_PER_MINUTE must be an integer") from exc
        return cls(redis_url, limit=limit)

    def check(self, principal: Principal, company_id: str) -> None:
        raw_key = f"{principal.subject}:{company_id}"
        digest = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
        key = f"eaw:ratelimit:{digest}"
        try:
            count = int(self.client.incr(key))
            if count == 1:
                self.client.expire(key, self.window_seconds)
            if count > self.limit:
                raise HTTPException(
                    status_code=429,
                    detail="Rate limit exceeded",
                    headers={"Retry-After": str(self.window_seconds)},
                )
        except HTTPException:
            raise
        except Exception as exc:
            required = os.environ.get("EAW_RATE_LIMIT_REQUIRED", "true").strip().lower() in {"1", "true", "yes", "on"}
            if required:
                raise HTTPException(status_code=503, detail="Rate limiting service is unavailable") from exc
