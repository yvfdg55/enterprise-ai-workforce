from __future__ import annotations

import json
import logging
import unittest

from runtime.observability import JsonFormatter, Metrics


class ObservabilityTests(unittest.TestCase):
    def test_metrics_use_bounded_labels_and_prometheus_format(self) -> None:
        metrics = Metrics("eaw-test")
        metrics.observe("GET", "/api/v1/health", 200, 0.01)
        metrics.observe("GET", "/api/v1/health", 503, 0.02)
        rendered = metrics.render()

        self.assertIn('eaw_http_requests_total{service="eaw-test",method="GET",route="/api/v1/health",status="200"} 1', rendered)
        self.assertIn('status="503"} 1', rendered)
        self.assertNotIn("query", rendered)
        self.assertNotIn("authorization", rendered.lower())

    def test_json_formatter_contains_only_safe_request_dimensions(self) -> None:
        record = logging.LogRecord("eaw-test", logging.INFO, __file__, 1, "http_request", (), None)
        record.service = "eaw-test"
        record.method = "GET"
        record.route = "/health"
        record.status_code = 200
        record.duration_ms = 1.25
        record.correlation_id = "trace-123"

        payload = json.loads(JsonFormatter().format(record))
        self.assertEqual(payload["route"], "/health")
        self.assertEqual(payload["correlation_id"], "trace-123")
        self.assertNotIn("headers", payload)
        self.assertNotIn("query", payload)


if __name__ == "__main__":
    unittest.main()
