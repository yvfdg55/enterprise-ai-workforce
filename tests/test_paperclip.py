from __future__ import annotations

import unittest
from unittest.mock import patch

import requests

from runtime.paperclip import PaperclipClient, PaperclipContractError


class FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self.payload = payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(response=self)

    def json(self):
        return self.payload


class PaperclipContractTests(unittest.TestCase):
    def test_list_create_and_pause_use_expected_contract(self):
        calls = []
        responses = [
            FakeResponse(200, {"agents": [{"id": "a1", "status": "paused"}]}),
            FakeResponse(200, {"agent": {"id": "a2", "status": "idle"}}),
            FakeResponse(200, {"agent": {"id": "a2", "status": "paused"}}),
        ]

        def request(method, url, **kwargs):
            calls.append((method, url, kwargs))
            return responses.pop(0)

        client = PaperclipClient("https://paperclip.internal", "secret", "company-a", request=request)
        self.assertEqual(client.list_agents()[0]["id"], "a1")
        self.assertEqual(client.create_agent({"name": "Agent"})["id"], "a2")
        self.assertEqual(client.pause_agent("a2")["status"], "paused")
        self.assertEqual([call[0] for call in calls], ["GET", "POST", "POST"])
        self.assertTrue(all(call[2]["headers"]["Authorization"] == "Bearer secret" for call in calls))
        self.assertEqual(calls[1][1], "https://paperclip.internal/api/companies/company-a/agents")

    def test_transient_upstream_failure_is_retried(self):
        responses = [FakeResponse(503, {}), FakeResponse(200, {"agents": []})]

        def request(_method, _url, **_kwargs):
            return responses.pop(0)

        client = PaperclipClient("https://paperclip.internal", "secret", "company-a", max_retries=1, request=request)
        with patch("runtime.paperclip.time.sleep") as sleep:
            self.assertEqual(client.list_agents(), [])
            sleep.assert_called_once()

    def test_invalid_pause_response_is_rejected(self):
        client = PaperclipClient(
            "https://paperclip.internal",
            "secret",
            "company-a",
            request=lambda *_args, **_kwargs: FakeResponse(200, {"agent": {"id": "a1", "status": "idle"}}),
        )
        with self.assertRaises(PaperclipContractError):
            client.pause_agent("a1")


if __name__ == "__main__":
    unittest.main()
