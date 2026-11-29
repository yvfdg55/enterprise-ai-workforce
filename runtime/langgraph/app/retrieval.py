"""Build deny-by-default Qdrant payload filters from trusted tenant context."""
from __future__ import annotations

from typing import Any
from urllib.parse import quote

import httpx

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


class QdrantRetriever:
    """Small HTTP client that never issues an unscoped vector query."""

    def __init__(self, base_url: str, timeout_seconds: float = 5.0) -> None:
        if not base_url.startswith(("http://", "https://")):
            raise ValueError("Qdrant URL must use HTTP or HTTPS")
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout_seconds

    def search(
        self,
        *,
        collection: str,
        query_vector: list[float],
        principal_kind: str,
        company_id: str | None = None,
        explicit_company_grants: set[str] | None = None,
        limit: int = 10,
        client: httpx.Client | None = None,
    ) -> list[dict[str, Any]]:
        if not collection or len(collection) > 128:
            raise ValueError("Qdrant collection is invalid")
        if not query_vector or len(query_vector) > 8192:
            raise ValueError("Query vector is invalid")
        if limit < 1 or limit > 100:
            raise ValueError("Result limit must be between 1 and 100")
        payload = {
            "query": query_vector,
            "limit": limit,
            "with_payload": True,
            "filter": build_qdrant_filter(
                principal_kind=principal_kind,
                company_id=company_id,
                explicit_company_grants=explicit_company_grants,
            ),
        }
        owns_client = client is None
        session = client or httpx.Client(timeout=self.timeout)
        try:
            response = session.post(
                f"{self.base_url}/collections/{quote(collection, safe='')}/points/query",
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
        finally:
            if owns_client:
                session.close()
        points = data.get("result", []) if isinstance(data, dict) else []
        if not isinstance(points, list):
            raise RuntimeError("Qdrant returned an invalid result")
        return [point for point in points if isinstance(point, dict)]
