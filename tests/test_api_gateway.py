from __future__ import annotations

import asyncio
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import runtime.api.app as api  # noqa: E402


def request(method: str, path: str, payload: dict | None = None) -> tuple[int, dict]:
    """Invoke the ASGI app without an optional HTTP client dependency."""
    parsed = urlsplit(path)
    body = b"" if payload is None else json.dumps(payload).encode("utf-8")
    pending = [{"type": "http.request", "body": body, "more_body": False}]
    sent: list[dict] = []

    async def receive() -> dict:
        if pending:
            return pending.pop(0)
        return {"type": "http.disconnect"}

    async def send(message: dict) -> None:
        sent.append(message)

    scope = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": parsed.path,
        "raw_path": parsed.path.encode("ascii"),
        "query_string": parsed.query.encode("ascii"),
        "root_path": "",
        "headers": [(b"host", b"testserver"), (b"content-type", b"application/json")],
        "client": ("127.0.0.1", 12345),
        "server": ("testserver", 80),
        "state": {},
    }
    asyncio.run(api.app(scope, receive, send))
    response_start = next(message for message in sent if message["type"] == "http.response.start")
    response_body = b"".join(
        message.get("body", b"") for message in sent if message["type"] == "http.response.body"
    )
    return response_start["status"], json.loads(response_body) if response_body else {}


class ApiGatewaySafetyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.demo_env = patch.dict(os.environ, {"EAW_DEMO_MODE": "true"})
        self.demo_env.start()
        api._reset_demo_state_for_tests()

    def tearDown(self) -> None:
        self.demo_env.stop()
        api._reset_demo_state_for_tests()

    def test_demo_mode_data_is_marked_and_templates_are_not_deployed(self) -> None:
        status, health = request("GET", "/api/v1/health")
        self.assertEqual(status, 200)
        self.assertEqual(health["mode"], "demo")
        self.assertEqual(health["data"]["status"], "ok")
        self.assertTrue(all(item["status"] == "not_configured" for item in health["integrations"].values()))

        status, companies = request("GET", "/api/v1/companies")
        self.assertEqual(status, 200)
        self.assertEqual(companies["mode"], "demo")
        self.assertEqual(companies["source"]["name"], "synthetic_demo_fixtures")
        self.assertEqual([item["id"] for item in companies["data"]["items"]], ["company-a"])
        self.assertEqual(companies["data"]["items"][0]["status"], "planned")
        self.assertEqual(companies["data"]["items"][0]["deployment_status"], "not_deployed")

        status, agents = request("GET", "/api/v1/agents")
        self.assertEqual(status, 200)
        self.assertEqual(agents["mode"], "demo")
        self.assertTrue(agents["data"]["items"])
        self.assertTrue(all(item["status"] == "template" for item in agents["data"]["items"]))
        self.assertTrue(all(item["deployment_status"] == "not_deployed" for item in agents["data"]["items"]))
        self.assertTrue(all(item["autonomy"] == "advisory_only" for item in agents["data"]["items"]))

        for endpoint in ("tasks", "approvals", "audit"):
            status, payload = request("GET", f"/api/v1/{endpoint}")
            self.assertEqual(status, 200)
            self.assertEqual(payload["mode"], "demo")
            self.assertTrue(all(item["company_id"] == "company-a" for item in payload["data"]["items"]))

        status, dashboard = request("GET", "/api/v1/dashboard")
        self.assertEqual(status, 200)
        self.assertEqual(dashboard["mode"], "demo")
        self.assertTrue(dashboard["data"]["metrics"])
        self.assertEqual(dashboard["data"]["autonomy"], "advisory_only")

    def test_live_business_routes_require_authentication_before_upstream_access(self) -> None:
        with patch.dict(os.environ, {"EAW_DEMO_MODE": "false"}):
            endpoints = [
                ("GET", "/api/v1/dashboard", None),
                ("GET", "/api/v1/companies", None),
                ("GET", "/api/v1/agents", None),
                ("GET", "/api/v1/tasks", None),
                ("GET", "/api/v1/approvals", None),
                ("GET", "/api/v1/audit", None),
                (
                    "POST",
                    "/api/v1/approvals/demo-approval-001/decision",
                    {"decision": "approve", "simulation": True},
                ),
            ]
            for method, path, payload in endpoints:
                with self.subTest(endpoint=path):
                    status, response = request(method, path, payload)
                    self.assertEqual(status, 401)
                    self.assertIn("Bearer", response["detail"])

            status, health = request("GET", "/api/v1/health")
            self.assertEqual(status, 200)
            self.assertEqual(health["mode"], "live")
            self.assertEqual(health["data"]["status"], "degraded")

    def test_request_company_filter_cannot_override_fixed_demo_scope(self) -> None:
        status, _ = request("GET", "/api/v1/agents?company_id=company-b")
        self.assertEqual(status, 403)
        status, _ = request("GET", "/api/v1/companies?company_id=company-c")
        self.assertEqual(status, 403)
        status, _ = request(
            "POST",
            "/api/v1/approvals/demo-approval-001/decision?company_id=company-b",
            {"decision": "approve", "simulation": True},
        )
        self.assertEqual(status, 403)
        status, approvals = request("GET", "/api/v1/approvals")
        self.assertEqual(status, 200)
        self.assertEqual(approvals["data"]["items"][0]["status"], "pending")

        # The body schema rejects attempted tenant claims instead of treating them as identity.
        status, _ = request(
            "POST",
            "/api/v1/approvals/demo-approval-001/decision",
            {"decision": "approve", "simulation": True, "company_id": "company-b"},
        )
        self.assertEqual(status, 422)

    def test_approval_decisions_are_memory_only_simulations(self) -> None:
        status, result = request(
            "POST",
            "/api/v1/approvals/demo-approval-001/decision",
            {"decision": "approve", "simulation": True},
        )
        self.assertEqual(status, 200)
        self.assertEqual(result["mode"], "demo")
        self.assertEqual(result["data"]["status"], "approved")
        self.assertEqual(result["data"]["actor"], "demo-admin")
        self.assertTrue(result["data"]["simulation_only"])
        self.assertFalse(result["data"]["execution_performed"])

        status, approvals = request("GET", "/api/v1/approvals")
        self.assertEqual(status, 200)
        self.assertEqual(approvals["data"]["items"][0]["status"], "approved")
        self.assertTrue(approvals["data"]["items"][0]["simulation_only"])
        status, audit = request("GET", "/api/v1/audit")
        self.assertEqual(status, 200)
        decision_event = audit["data"]["items"][-1]
        self.assertEqual(decision_event["actor"], "demo-admin")
        self.assertTrue(decision_event["simulation_only"])
        self.assertFalse(decision_event["execution_performed"])

        status, duplicate = request(
            "POST",
            "/api/v1/approvals/demo-approval-001/decision",
            {"decision": "reject", "simulation": True},
        )
        self.assertEqual(status, 409)
        self.assertIn("already been decided", duplicate["detail"])

    def test_public_health_does_not_return_environment_values(self) -> None:
        secret_values = {
            "PAPERCLIP_TOKEN": "paperclip-secret-test-value",
            "DATABASE_URL": "postgres://private-user:private-pass@db.example/private",
            "UPSTREAM_API_KEY": "upstream-secret-test-value",
        }
        with patch.dict(os.environ, secret_values):
            status, health = request("GET", "/api/v1/health")
        self.assertEqual(status, 200)
        self.assertEqual(set(item["status"] for item in health["integrations"].values()), {"not_configured"})
        serialized = json.dumps(health)
        for secret in secret_values.values():
            self.assertNotIn(secret, serialized)
        for variable_name in secret_values:
            self.assertNotIn(variable_name, serialized)


if __name__ == "__main__":
    unittest.main()
