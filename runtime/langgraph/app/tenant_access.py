from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any


class AccessDenied(PermissionError):
    """Raised when a principal has no authorized tenant scope."""


_GROUP_COLLECTIONS = frozenset(
    {"approved_group_kpis", "consolidated_reports"}
)
_GROUP_PROHIBITED_CATEGORIES = frozenset(
    {
        "employee_personal_files",
        "customer_personal_data",
        "unrestricted_company_records",
        "confidential_contracts",
    }
)
_COMPANY_CLASSIFICATIONS = frozenset({"internal", "confidential"})


def filter_documents(
    documents: Iterable[Mapping[str, Any]],
    *,
    principal_kind: str,
    principal_company_id: str | None = None,
    explicit_company_grants: Iterable[str] = (),
) -> list[Mapping[str, Any]]:
    """Return only documents allowed by the tenant policy.

    ``principal_company_id`` and ``explicit_company_grants`` must come from a
    trusted authenticated Paperclip context, never directly from request data.
    Apply this filter before documents are sent to a vector search or model.
    """
    if principal_kind not in {"company_agent", "group_office"}:
        raise AccessDenied("Unknown principal type")

    if principal_kind == "company_agent" and not principal_company_id:
        raise AccessDenied("Company agent has no authenticated company scope")

    permitted_company_ids = {principal_company_id} if principal_company_id else set()
    permitted_company_ids.update(explicit_company_grants)

    allowed: list[Mapping[str, Any]] = []
    for document in documents:
        company_id = document.get("company_id")
        collection = document.get("collection")
        classification = document.get("classification")
        source_id = document.get("source_id")

        # Missing tenant/source labels are never treated as shared data.
        if not all((company_id, collection, classification, source_id)):
            continue

        if principal_kind == "company_agent":
            if (
                company_id in permitted_company_ids
                and classification in _COMPANY_CLASSIFICATIONS
            ):
                allowed.append(document)
            continue

        categories = set(document.get("data_categories", []))
        has_approval = all(
            document.get(field)
            for field in ("approved_by", "approved_at", "source_company_ids")
        )
        if (
            collection in _GROUP_COLLECTIONS
            and document.get("group_approved") is True
            and has_approval
            and not categories.intersection(_GROUP_PROHIBITED_CATEGORIES)
            and classification in _COMPANY_CLASSIFICATIONS
        ):
            allowed.append(document)

    return allowed
