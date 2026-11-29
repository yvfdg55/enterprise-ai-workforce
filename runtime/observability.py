"""Small dependency-free observability primitives for EAW services.

The module deliberately avoids exporting request data, headers, query strings, or
configuration values. Metrics use bounded route labels to prevent cardinality
explosions and logs are JSON records suitable for a collector such as Fluent Bit.
"""
from __future__ import annotations

import json
import logging
import time
import uuid
from collections import Counter, defaultdict
from threading import Lock
from typing import Any, Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import PlainTextResponse


class JsonFormatter(logging.Formatter):
    """Render standard logging records as one safe JSON object per line."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(record.created)),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key in ("service", "method", "route", "status_code", "duration_ms", "correlation_id"):
            value = getattr(record, key, None)
            if value is not None:
                payload[key] = value
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def configure_json_logging(service: str) -> None:
    """Configure the root logger once while retaining application handlers."""
    root = logging.getLogger()
    if not root.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        root.addHandler(handler)
    root.setLevel(logging.INFO)
    logging.getLogger(service).info("service_started", extra={"service": service})


class Metrics:
    def __init__(self, service: str) -> None:
        self.service = service
        self._lock = Lock()
        self._requests: Counter[tuple[str, str, int]] = Counter()
        self._durations: defaultdict[tuple[str, str], float] = defaultdict(float)

    def observe(self, method: str, route: str, status_code: int, duration_seconds: float) -> None:
        # Route is supplied by the ASGI router and never contains query values.
        safe_route = route if route.startswith("/") and len(route) <= 120 else "<unmatched>"
        key = (method.upper(), safe_route, status_code)
        with self._lock:
            self._requests[key] += 1
            self._durations[(method.upper(), safe_route)] += duration_seconds

    def render(self) -> str:
        lines = [
            "# HELP eaw_http_requests_total Total HTTP requests by method, route, and status.",
            "# TYPE eaw_http_requests_total counter",
        ]
        with self._lock:
            for (method, route, status), count in sorted(self._requests.items()):
                lines.append(
                    f'eaw_http_requests_total{{service="{self.service}",method="{method}",route="{route}",status="{status}"}} {count}'
                )
            lines.extend([
                "# HELP eaw_http_request_duration_seconds_total Total observed request duration.",
                "# TYPE eaw_http_request_duration_seconds_total counter",
            ])
            for (method, route), duration in sorted(self._durations.items()):
                lines.append(
                    f'eaw_http_request_duration_seconds_total{{service="{self.service}",method="{method}",route="{route}"}} {duration:.6f}'
                )
        return "\n".join(lines) + "\n"


class ObservabilityMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: Any, service: str, metrics: Metrics) -> None:
        super().__init__(app)
        self.service = service
        self.metrics = metrics
        self.logger = logging.getLogger(service)

    async def dispatch(self, request: Request, call_next: Callable[..., Any]) -> Any:
        correlation_id = request.headers.get("x-correlation-id") or str(uuid.uuid4())
        started = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            response.headers["X-Correlation-ID"] = correlation_id
            return response
        finally:
            duration = time.perf_counter() - started
            route = request.scope.get("route").path if request.scope.get("route") else request.url.path
            self.metrics.observe(request.method, route, status_code, duration)
            self.logger.info(
                "http_request",
                extra={
                    "service": self.service,
                    "method": request.method,
                    "route": route,
                    "status_code": status_code,
                    "duration_ms": round(duration * 1000, 3),
                    "correlation_id": correlation_id,
                },
            )


def install_observability(app: Any, service: str) -> Metrics:
    metrics = Metrics(service)
    app.add_middleware(ObservabilityMiddleware, service=service, metrics=metrics)

    @app.get("/metrics", include_in_schema=False)
    def metrics_endpoint() -> PlainTextResponse:
        return PlainTextResponse(metrics.render(), media_type="text/plain; version=0.0.4")

    configure_json_logging(service)
    return metrics
