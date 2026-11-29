from __future__ import annotations

import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runtime" / "langgraph"))
from app.retrieval import QdrantRetriever, build_qdrant_filter
from app.tenant_access import AccessDenied


class QdrantFilterTests(unittest.TestCase):
    def test_company_filter_is_scoped_and_classified(self) -> None:
        result = build_qdrant_filter(principal_kind="company_agent", company_id="company-a")
        self.assertIn({"key": "company_id", "match": {"any": ["company-a"]}}, result["must"])
        self.assertIn(
            {"key": "classification", "match": {"any": ["internal", "confidential"]}},
            result["must"],
        )
        self.assertTrue(result["must_not"])

    def test_explicit_grants_are_limited_to_filter_scope(self) -> None:
        result = build_qdrant_filter(
            principal_kind="company_agent",
            company_id="company-a",
            explicit_company_grants={"company-b"},
        )
        company_filter = next(item for item in result["must"] if item["key"] == "company_id")
        self.assertEqual(company_filter["match"]["any"], ["company-a", "company-b"])

    def test_group_filter_requires_approved_aggregate_payload(self) -> None:
        result = build_qdrant_filter(principal_kind="group_office")
        self.assertIn({"key": "group_approved", "match": {"value": True}}, result["must"])
        self.assertIn("confidential_contracts", result["must_not"][0]["match"]["any"])

    def test_unknown_or_unscoped_principal_is_denied(self) -> None:
        with self.assertRaises(AccessDenied):
            build_qdrant_filter(principal_kind="unknown", company_id="company-a")
        with self.assertRaises(AccessDenied):
            build_qdrant_filter(principal_kind="company_agent")

    def test_http_search_always_sends_tenant_filter(self) -> None:
        class Response:
            def raise_for_status(self):
                return None

            def json(self):
                return {"result": [{"id": "r1", "payload": {"company_id": "company-a"}}]}

        class Client:
            def __init__(self):
                self.url = None
                self.payload = None

            def post(self, url, json):
                self.url = url
                self.payload = json
                return Response()

        client = Client()
        rows = QdrantRetriever("https://qdrant.internal").search(
            collection="company-a-docs",
            query_vector=[0.1, 0.2],
            principal_kind="company_agent",
            company_id="company-a",
            client=client,
        )
        self.assertEqual(rows[0]["payload"]["company_id"], "company-a")
        self.assertIn("filter", client.payload)
        self.assertIn("company-a", str(client.payload["filter"]))


if __name__ == "__main__":
    unittest.main()
