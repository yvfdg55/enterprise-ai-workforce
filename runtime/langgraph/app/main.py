from __future__ import annotations

import os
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
from runtime.security import Principal, authorize_company, require_principal

app = FastAPI(
    title="Enterprise AI Workforce - LangGraph Runtime",
    version="1.0.0",
    description="Specialized workflows runtime. Paperclip remains responsible for agent and task management.",
)

_audit_store: AuditStore | None = None


def _get_audit_store() -> AuditStore:
    global _audit_store
    if _audit_store is None:
        _audit_store = AuditStore.from_environment()
    return _audit_store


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
) -> dict[str, Any]:
    company_id = authorize_company(principal, request.company_id)
    task_type = {
        "financial-review": "financial_analysis",
        "sales-analysis": "general_research",
        "executive-report": "summarization",
    }.get(workflow_name)
    if task_type is None:
        raise HTTPException(status_code=404, detail=f"Unknown workflow: {workflow_name}")

    result: dict[str, Any]
    if workflow_name == "financial-review":
        result = run_financial_review(company_id, request.input)
    elif workflow_name == "sales-analysis":
        result = run_sales_analysis(company_id, request.input)
    else:
        result = run_executive_report(company_id, request.input)

    trace_id = correlation_id or str(uuid.uuid4())
    try:
        _get_audit_store().append(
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

    return {
        "workflow": workflow_name,
        "company_id": company_id,
        "requested_by": principal.subject,
        "correlation_id": trace_id,
        "model_route": route_for_task(task_type),
        "approval_required": requires_human_approval(workflow_name),
        "result": result,
    }
