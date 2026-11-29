"""Workflow-facing Qdrant retrieval with an allowlisted collection contract."""
from __future__ import annotations

import os
from typing import Any, Iterable

from app.retrieval import QdrantRetriever


WORKFLOW_COLLECTIONS = {
    "financial-review": "company-finance",
    "sales-analysis": "company-sales",
    "executive-report": "consolidated-reports",
}


def retrieve_for_workflow(
    workflow_name: str,
    company_id: str,
    payload: dict[str, Any],
    *,
    principal_kind: str,
    explicit_company_grants: Iterable[str] = (),
    retriever: QdrantRetriever | None = None,
) -> list[dict[str, Any]]:
    """Retrieve only when requested, while always applying the tenant policy.

    The collection is selected from a server-side workflow allowlist. A client
    cannot choose an arbitrary Qdrant collection through workflow input.
    """
    request = payload.get("retrieval")
    if request is None:
        return []
    if not isinstance(request, dict):
        raise ValueError("retrieval must be an object")
    query_vector = request.get("query_vector")
    if not isinstance(query_vector, list) or not all(isinstance(value, (int, float)) for value in query_vector):
        raise ValueError("retrieval.query_vector must be a numeric list")
    expected_collection = WORKFLOW_COLLECTIONS.get(workflow_name)
    if expected_collection is None:
        raise ValueError("Workflow has no approved retrieval collection")
    requested_collection = request.get("collection", expected_collection)
    if requested_collection != expected_collection:
        raise ValueError("Requested collection is not approved for this workflow")
    if retriever is None:
        base_url = os.environ.get("QDRANT_URL", "").strip()
        if not base_url:
            raise RuntimeError("QDRANT_URL must be configured when retrieval is requested")
        retriever = QdrantRetriever(base_url)
    return retriever.search(
        collection=expected_collection,
        query_vector=query_vector,
        principal_kind=principal_kind,
        company_id=company_id,
        explicit_company_grants=set(explicit_company_grants),
        limit=int(request.get("limit", 10)),
    )
