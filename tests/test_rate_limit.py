from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from runtime.rate_limit import RateLimiter
from runtime.security import Principal


class FakeRedis:
    def __init__(self):
        self.counts = {}
        self.expirations = {}

    def incr(self, key):
        self.counts[key] = self.counts.get(key, 0) + 1
        return self.counts[key]

    def expire(self, key, seconds):
        self.expirations[key] = seconds
        return True


class FailingRedis:
    def incr(self, _key):
        raise OSError("redis unavailable")


class RateLimitTests(unittest.TestCase):
    def test_limit_is_scoped_and_enforced(self):
        limiter = RateLimiter("redis://test", limit=2, window_seconds=60)
        limiter.client = FakeRedis()
        principal = Principal("user-1", frozenset(), frozenset({"company-a"}), {})
        limiter.check(principal, "company-a")
        limiter.check(principal, "company-a")
        with self.assertRaisesRegex(HTTPException, "Rate limit exceeded"):
            limiter.check(principal, "company-a")

    def test_redis_failure_fails_closed_when_required(self):
        limiter = RateLimiter("redis://test", limit=2)
        limiter.client = FailingRedis()
        principal = Principal("user-1", frozenset(), frozenset({"company-a"}), {})
        with patch.dict(os.environ, {"EAW_RATE_LIMIT_REQUIRED": "true"}):
            with self.assertRaisesRegex(HTTPException, "Rate limiting service is unavailable"):
                limiter.check(principal, "company-a")


if __name__ == "__main__":
    unittest.main()
