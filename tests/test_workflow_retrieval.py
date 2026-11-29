from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime" / "langgraph"))

from app.workflows.financial_review import run_financial_review  # noqa: E402
from app.workflows.retrieval_context import retrieve_for_workflow  # noqa: E402


class WorkflowRetrievalTests(unittest.TestCase):
    def test_workflow_passes_server_allowlisted_collection_and_tenant_context(self) -> None:
        retriever = Mock()
        retriever.search.return_value = [{"id": "finance-1", "payload": {"company_id": "company-a"}}]
        payload = {
            "retrieval": {
                "query_vector": [0.1, 0.2, 0.3],
                "limit": 5,
            },
            "financial_indicators": ["revenue"],
        }

        result = run_financial_review(
            "company-a",
            payload,
            principal_kind="company_agent",
            explicit_company_grants={"company-b"},
            retriever=retriever,
        )

        retriever.search.assert_called_once_with(
            collection="company-finance",
            query_vector=[0.1, 0.2, 0.3],
            principal_kind="company_agent",
            company_id="company-a",
            explicit_company_grants={"company-b"},
            limit=5,
        )
        self.assertEqual(result["retrieved_documents"][0]["id"], "finance-1")
        self.assertEqual(result["status"], "analyzed")

    def test_client_cannot_select_another_workflow_collection(self) -> None:
        with self.assertRaisesRegex(ValueError, "not approved"):
            retrieve_for_workflow(
                "financial-review",
                "company-a",
                {"retrieval": {"collection": "company-sales", "query_vector": [0.1]}},
                principal_kind="company_agent",
                retriever=Mock(),
            )

    def test_retrieval_requires_qdrant_configuration_when_requested(self) -> None:
        with patch.dict("os.environ", {}, clear=False):
            with patch("app.workflows.retrieval_context.os.environ.get", return_value=""):
                with self.assertRaisesRegex(RuntimeError, "QDRANT_URL"):
                    retrieve_for_workflow(
                        "financial-review",
                        "company-a",
                        {"retrieval": {"query_vector": [0.1]}},
                        principal_kind="company_agent",
                    )

    def test_workflow_without_retrieval_remains_offline_and_deterministic(self) -> None:
        result = run_financial_review("company-a", {"financial_indicators": ["revenue"]})
        self.assertEqual(result["retrieved_documents"], [])
        self.assertEqual(result["analysis"]["financial_indicators"], ["revenue"])


if __name__ == "__main__":
    unittest.main()
