from __future__ import annotations

import sys
import unittest
from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "runtime" / "langgraph"))

from app.tenant_access import AccessDenied, filter_documents  # noqa: E402


class V1ConfigurationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.company = yaml.safe_load(
            (PROJECT_ROOT / "agents/company-a.yaml").read_text(encoding="utf-8")
        )
        cls.group = yaml.safe_load(
            (PROJECT_ROOT / "config/group.yaml").read_text(encoding="utf-8")
        )
        cls.approvals = yaml.safe_load(
            (PROJECT_ROOT / "config/approval-policy.yaml").read_text(encoding="utf-8")
        )
        cls.access = yaml.safe_load(
            (PROJECT_ROOT / "knowledge/access-control/policy.yaml").read_text(encoding="utf-8")
        )

    def test_ten_unique_bilingual_agents_with_valid_reporting_lines(self) -> None:
        agents = self.company["agents"]
        ids = [agent["id"] for agent in agents]
        self.assertEqual(len(agents), 10)
        self.assertEqual(len(ids), len(set(ids)))
        known_ids = set(ids)

        for agent in agents:
            self.assertIn("ar", agent["name"])
            self.assertIn("en", agent["name"])
            self.assertIn("ar", agent["instructions"])
            self.assertIn("en", agent["instructions"])
            self.assertEqual(agent["adapter_type"], "opencode_local")
            parent = agent.get("reports_to")
            self.assertTrue(parent is None or parent in known_ids)

    def test_three_sample_companies_remain_planned_not_claimed_as_created(self) -> None:
        companies = self.group["companies"]
        self.assertEqual({company["id"] for company in companies}, {
            "company-a", "company-b", "company-c"
        })
        self.assertTrue(all(company["status"] == "planned" for company in companies))

    def test_default_policy_is_advisory_and_denies_execution(self) -> None:
        policy = self.approvals["default_policy"]
        self.assertEqual(policy["mode"], "advisory_only")
        self.assertFalse(policy["agent_permissions"]["execute"])
        self.assertFalse(policy["agent_permissions"]["modify_source_records"])
        self.assertTrue(self.approvals["security"]["default_deny"])
        self.assertTrue(self.approvals["security"]["prevent_cross_company_access"])

    def test_access_policy_defaults_to_deny_and_filters_before_search(self) -> None:
        policy = self.access["policy"]
        self.assertEqual(policy["default_decision"], "deny")
        self.assertTrue(policy["apply_filter_before_vector_search"])
        self.assertEqual(
            self.access["company_agents"]["cross_company_access"],
            "explicit_grant_only",
        )


class TenantAccessTests(unittest.TestCase):
    def test_company_agent_only_gets_own_company_documents_by_default(self) -> None:
        documents = [
            {"company_id": "company-a", "collection": "company-a-finance", "classification": "confidential", "source_id": "a1"},
            {"company_id": "company-b", "collection": "company-b-finance", "classification": "confidential", "source_id": "b1"},
        ]
        result = filter_documents(
            documents,
            principal_kind="company_agent",
            principal_company_id="company-a",
        )
        self.assertEqual([document["source_id"] for document in result], ["a1"])

    def test_explicit_company_grant_is_required_for_cross_company_documents(self) -> None:
        documents = [
            {"company_id": "company-b", "collection": "company-b-finance", "classification": "internal", "source_id": "b1"}
        ]
        denied = filter_documents(
            documents,
            principal_kind="company_agent",
            principal_company_id="company-a",
        )
        allowed = filter_documents(
            documents,
            principal_kind="company_agent",
            principal_company_id="company-a",
            explicit_company_grants={"company-b"},
        )
        self.assertEqual(denied, [])
        self.assertEqual(len(allowed), 1)

    def test_group_office_only_gets_approved_aggregate_collections(self) -> None:
        approved = {
            "company_id": "company-a",
            "collection": "consolidated_reports",
            "classification": "internal",
            "source_id": "report-1",
            "group_approved": True,
            "approved_by": "board-user-1",
            "approved_at": "2026-01-01T00:00:00Z",
            "source_company_ids": ["company-a", "company-b"],
            "data_categories": ["approved_group_kpis"],
        }
        raw_company_data = {
            **approved,
            "collection": "company-a-finance",
            "source_id": "raw-1",
        }
        personal_data = {
            **approved,
            "source_id": "personal-1",
            "data_categories": ["employee_personal_files"],
        }
        result = filter_documents(
            [approved, raw_company_data, personal_data],
            principal_kind="group_office",
        )
        self.assertEqual([document["source_id"] for document in result], ["report-1"])

    def test_missing_company_scope_is_denied(self) -> None:
        with self.assertRaises(AccessDenied):
            filter_documents([], principal_kind="company_agent")

    def test_documents_missing_tenant_metadata_are_denied(self) -> None:
        result = filter_documents(
            [{"collection": "company-a-finance", "classification": "internal", "source_id": "x"}],
            principal_kind="company_agent",
            principal_company_id="company-a",
        )
        self.assertEqual(result, [])


if __name__ == "__main__":
    unittest.main()
