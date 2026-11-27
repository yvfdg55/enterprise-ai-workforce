from __future__ import annotations

# Workflows are advisory by default. Human approval is required before high-impact actions.
_APPROVAL_REQUIRED = {
    "financial-review": True,
    "sales-analysis": True,
    "executive-report": True,
}


def requires_human_approval(workflow_name: str) -> bool:
    return _APPROVAL_REQUIRED.get(workflow_name, True)
