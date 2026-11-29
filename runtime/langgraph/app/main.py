from __future__ import annotations

import os
import hashlib
import json
import uuid
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from app.approvals import requires_human_approval
from app.model_router import route_for_task
from app.workflows.executive_report import run_executive_report
from app.workflows.financial_review import run_financial_review
from app.workflows.sales_analysis import run_sales_analysis
from runtime.audit import AuditEvent, AuditStore
from runtime.rate_limit import RateLimiter
from runtime.security import Principal, authorize_company, require_principal
from runtime.observability import install_observability

app = FastAPI(
    title="Enterprise AI Workforce - LangGraph Runtime",
    version="1.0.0",
    description="Specialized workflows runtime. Paperclip remains responsible for agent and task management.",
)
install_observability(app, "eaw-langgraph")

_audit_store: AuditStore | None = None
_rate_limiter: RateLimiter | None = None


def _get_audit_store() -> AuditStore:
    global _audit_store
    if _audit_store is None:
        _audit_store = AuditStore.from_environment()
    return _audit_store


def _get_rate_limiter() -> RateLimiter:
    global _rate_limiter
    if _rate_limiter is None:
        _rate_limiter = RateLimiter.from_environment()
    return _rate_limiter


class WorkflowRequest(BaseModel):
    company_id: str = Field(min_length=1)
    input: dict[str, Any] = Field(default_factory=dict)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "langgraph-runtime"}


@app.get("/ready")
def ready() -> dict[str, str]:
    return {"status": "ready", "service": "langgraph-runtime"}


@app.post("/workflows/{workflow_name}")
def execute_workflow(
    workflow_name: str,
    request: WorkflowRequest,
    principal: Principal = Depends(require_principal),
    correlation_id: str | None = Header(default=None, alias="X-Correlation-ID"),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> dict[str, Any]:
    if not idempotency_key:
        raise HTTPException(status_code=400, detail="Idempotency-Key is required")
    if len(idempotency_key) > 200:
        raise HTTPException(status_code=400, detail="Idempotency-Key is too long")
    company_id = authorize_company(principal, request.company_id)
    _get_rate_limiter().check(principal, company_id)
    principal_kind = "group_office" if principal.is_group_admin else "company_agent"
    trusted_grants = principal.claims.get("company_grants", [])
    if not isinstance(trusted_grants, (list, tuple, set)):
        trusted_grants = []
    explicit_company_grants = {
        str(grant) for grant in trusted_grants
        if str(grant).strip()
    }
    request_hash = hashlib.sha256(
        json.dumps(
            {"workflow": workflow_name, "company_id": company_id, "input": request.input},
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    try:
        audit_store = _get_audit_store()
        previous = audit_store.get_idempotent(idempotency_key, principal.subject, company_id)
        if previous is not None:
            previous_hash, previous_response = previous
            if previous_hash != request_hash:
                raise HTTPException(status_code=409, detail="Idempotency-Key was used with a different request")
            return {**previous_response, "idempotent_replay": True}
    except HTTPException:
        raise
    except Exception as exc:
        if os.environ.get("EAW_AUDIT_REQUIRED", "true").strip().lower() in {"1", "true", "yes", "on"}:
            raise HTTPException(status_code=503, detail="Durable workflow state is unavailable") from exc
    task_type = {
        "financial-review": "financial_analysis",
        "sales-analysis": "general_research",
        "executive-report": "summarization",
    }.get(workflow_name)
    if task_type is None:
        raise HTTPException(status_code=404, detail=f"Unknown workflow: {workflow_name}")

    result: dict[str, Any]
    if workflow_name == "financial-review":
        result = run_financial_review(
            company_id,
            request.input,
            principal_kind=principal_kind,
            explicit_company_grants=explicit_company_grants,
        )
    elif workflow_name == "sales-analysis":
        result = run_sales_analysis(
            company_id,
            request.input,
            principal_kind=principal_kind,
            explicit_company_grants=explicit_company_grants,
        )
    else:
        result = run_executive_report(
            company_id,
            request.input,
            principal_kind=principal_kind,
            explicit_company_grants=explicit_company_grants,
        )

    trace_id = correlation_id or str(uuid.uuid4())
    try:
        audit_store.append(
            AuditEvent(
                event_type="workflow.completed",
                actor_subject=principal.subject,
                company_id=company_id,
                correlation_id=trace_id,
                decision="advisory_only",
                metadata={"workflow": workflow_name, "approval_required": requires_human_approval(workflow_name)},
            )
        )
    except Exception as exc:
        if os.environ.get("EAW_AUDIT_REQUIRED", "true").strip().lower() in {"1", "true", "yes", "on"}:
            raise HTTPException(status_code=503, detail="Audit persistence is unavailable") from exc

    response = {
        "workflow": workflow_name,
        "company_id": company_id,
        "requested_by": principal.subject,
        "correlation_id": trace_id,
        "model_route": route_for_task(task_type),
        "approval_required": requires_human_approval(workflow_name),
        "result": result,
    }
    try:
        audit_store.put_idempotent(
            idempotency_key,
            principal.subject,
            company_id,
            request_hash,
            response,
        )
    except Exception as exc:
        if os.environ.get("EAW_AUDIT_REQUIRED", "true").strip().lower() in {"1", "true", "yes", "on"}:
            raise HTTPException(status_code=503, detail="Durable workflow state is unavailable") from exc
    return response
