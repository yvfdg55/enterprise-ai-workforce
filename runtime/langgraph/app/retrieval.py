"""Build deny-by-default Qdrant payload filters from trusted tenant context."""
from __future__ import annotations

from typing import Any

from app.tenant_access import AccessDenied


def build_qdrant_filter(
    *,
    principal_kind: str,
    company_id: str | None = None,
    explicit_company_grants: set[str] | None = None,
) -> dict[str, Any]:
    grants = explicit_company_grants or set()
    if principal_kind not in {"company_agent", "group_office"}:
        raise AccessDenied("Unknown principal type")
    if principal_kind == "company_agent":
        if not company_id:
            raise AccessDenied("Company agent has no authenticated company scope")
        allowed_companies = {company_id, *grants}
        return {
            "must": [
                {"key": "company_id", "match": {"any": sorted(allowed_companies)}},
                {"key": "classification", "match": {"any": ["internal", "confidential"]}},
            ],
            "must_not": [
                {"key": "data_categories", "match": {"any": ["employee_personal_files", "customer_personal_data"]}}
            ],
        }
    return {
        "must": [
            {"key": "collection", "match": {"any": ["approved_group_kpis", "consolidated_reports"]}},
            {"key": "group_approved", "match": {"value": True}},
            {"key": "classification", "match": {"any": ["internal", "confidential"]}},
        ],
        "must_not": [
            {"key": "data_categories", "match": {"any": [
                "employee_personal_files",
                "customer_personal_data",
                "unrestricted_company_records",
                "confidential_contracts",
            ]}}
        ],
    }
