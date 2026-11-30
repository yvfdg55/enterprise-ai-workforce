"""Read-only EAW API gateway with an explicitly isolated synthetic demo mode.

This gateway does not read Paperclip accounts, database snapshots, secrets, or
LangGraph runtime state. Live business APIs remain unavailable until a trusted
identity and an upstream Paperclip adapter have been implemented and verified.
"""
from __future__ import annotations

import os
import hashlib
import json
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

import yaml
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, ConfigDict

from runtime.security import Principal, authenticate, authorize_company
from runtime.observability import install_observability
from runtime.audit import AuditEvent, AuditStore
from runtime.paperclip import PaperclipClient, PaperclipContractError

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEMO_COMPANY_ID = "company-a"
DEMO_ACTOR = "demo-admin"

app = FastAPI(
    title="Enterprise AI Workforce API",
    version="1.0.0",
    description="Tenant-scoped read API; synthetic demo data only when EAW_DEMO_MODE=true.",
)
install_observability(app, "eaw-api")

INTEGRATION_NAMES = (
    "trusted_identity",
    "paperclip",
    "runner",
    "database",
    "redis",
    "qdrant",
    "model_provider",
)


def _demo_enabled() -> bool:
    """Read the mode at request time; unset and unrecognized values fail closed."""
    return os.environ.get("EAW_DEMO_MODE", "false").strip().lower() in {"1", "true", "yes", "on"}


def _require_demo_mode() -> None:
    if not _demo_enabled():
        raise HTTPException(
            status_code=503,
            detail="Business API unavailable: trusted identity and upstream Paperclip adapter are not configured.",
        )


def _principal(authorization: str | None = Header(default=None)) -> Principal:
    """Use a fixed synthetic principal only in Demo; Live always validates OIDC."""
    if _demo_enabled():
        return Principal(DEMO_ACTOR, frozenset({"demo-user"}), frozenset({DEMO_COMPANY_ID}), {})
    return authenticate(authorization)


def _company_scope(requested_company_id: str | None, principal: Principal) -> str:
    return authorize_company(principal, requested_company_id)


def _load_yaml(relative_path: str) -> dict:
    path = PROJECT_ROOT / relative_path
    with path.open("r", encoding="utf-8") as source:
        value = yaml.safe_load(source)
    if not isinstance(value, dict):
        raise RuntimeError(f"Expected a YAML mapping in {relative_path}")
    return value


# These checked-in YAML files are configuration templates, not live account data.
_GROUP_CONFIG = _load_yaml("config/group.yaml")
_COMPANY_CONFIG = _load_yaml("agents/company-a.yaml")


def _build_demo_companies() -> list[dict]:
    records: list[dict] = []
    for company in _GROUP_CONFIG.get("companies", []):
        records.append(
            {
                "id": str(company["id"]),
                "name": str(company["name"]),
                "status": str(company.get("status", "planned")),
                "deployment_status": "not_deployed",
                "departments": list(company.get("departments", [])),
                "data_classification": "synthetic_demo_configuration",
                "demo": True,
            }
        )
    return records


def _build_demo_agents() -> list[dict]:
    records: list[dict] = []
    for agent in _COMPANY_CONFIG.get("agents", []):
        name = agent.get("name", {})
        records.append(
            {
                "id": str(agent["id"]),
                "company_id": DEMO_COMPANY_ID,
                "name": str(name.get("en", agent["id"])) if isinstance(name, dict) else str(name),
                "role": str(agent.get("role", "template")),
                "title": str(agent.get("title", "")),
                "reports_to": agent.get("reports_to"),
                "adapter_type": str(agent.get("adapter_type", "template")),
                "status": "template",
                "deployment_status": "not_deployed",
                "data_classification": "synthetic_demo_configuration",
                "demo": True,
                "autonomy": "advisory_only",
            }
        )
    return records


_DEMO_COMPANIES = _build_demo_companies()
_DEMO_AGENTS = _build_demo_agents()
_DEMO_TASKS: list[dict] = [
    {
        "id": "demo-task-001",
        "company_id": DEMO_COMPANY_ID,
        "title": "Review sample quarterly performance metrics",
        "status": "illustrative",
        "assigned_agent_id": "company-ceo",
        "demo": True,
        "data_classification": "synthetic_demo",
        "execution_performed": False,
    }
]
_INITIAL_APPROVALS: list[dict] = [
    {
        "id": "demo-approval-001",
        "company_id": DEMO_COMPANY_ID,
        "title": "Illustrative quarterly report review",
        "status": "pending",
        "requested_by": "demo-requester",
        "decision_by": None,
        "decision_at": None,
        "simulation_only": True,
        "demo": True,
        "data_classification": "synthetic_demo",
    }
]
_DEMO_APPROVALS: dict[str, dict] = {item["id"]: item for item in deepcopy(_INITIAL_APPROVALS)}
_DEMO_AUDIT: list[dict] = [
    {
        "id": "demo-audit-001",
        "company_id": DEMO_COMPANY_ID,
        "event": "demo_dataset_initialized",
        "actor": "system",
        "simulation_only": True,
        "demo": True,
        "data_classification": "synthetic_demo",
    }
]

_audit_store: AuditStore | None = None


class ApprovalDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approve", "reject"]
    simulation: Literal[True]


class AgentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    role: str
    title: str = ""
    adapter_type: str = "paperclip"
    confirmation: Literal[True]


class AgentPauseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmation: Literal[True]


def _envelope(data: dict | list, *, demo: bool | None = None) -> dict:
    is_demo = _demo_enabled() if demo is None else demo
    return {
        "mode": "demo" if is_demo else "live",
        "source": {
            "name": "synthetic_demo_fixtures" if is_demo else "eaw_gateway_unconfigured",
            "id": "config/group.yaml+agents/company-a.yaml" if is_demo else None,
            "checkedAt": datetime.now(timezone.utc).isoformat(),
        },
        "integrations": {
            name: {
                "status": "not_configured",
                "reason": "Trusted live integration has not been verified.",
            }
            for name in INTEGRATION_NAMES
        },
        "data": data,
    }


def _company_record(company_id: str) -> dict:
    for company in _DEMO_COMPANIES:
        if company["id"] == company_id:
            return company
    raise HTTPException(status_code=404, detail="Company not found.")


def _items_envelope(items: list[dict], company_id: str) -> dict:
    scoped = [item for item in items if item.get("company_id", item.get("id")) == company_id]
    return _envelope({"items": deepcopy(scoped), "total": len(scoped)})


def _live_paperclip(company_id: str) -> PaperclipClient:
    base_url = os.environ.get("PAPERCLIP_BASE_URL", "").strip()
    token = os.environ.get("PAPERCLIP_TOKEN", "").strip()
    if not base_url or not token:
        raise HTTPException(status_code=503, detail="Live Paperclip integration is not configured")
    try:
        return PaperclipClient(
            base_url=base_url,
            token=token,
            company_id=company_id,
            timeout_seconds=float(os.environ.get("PAPERCLIP_TIMEOUT_SECONDS", "15")),
        )
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="Live Paperclip integration is invalid") from exc


def _audit_live_read(principal: Principal, company_id: str, correlation_id: str) -> None:
    global _audit_store
    try:
        if _audit_store is None:
            _audit_store = AuditStore.from_environment()
        _audit_store.append(
            AuditEvent(
                event_type="api.agents.read",
                actor_subject=principal.subject,
                company_id=company_id,
                correlation_id=correlation_id,
                decision="allowed",
                metadata={"source": "paperclip", "operation": "list_agents"},
            )
        )
    except Exception as exc:
        if os.environ.get("EAW_AUDIT_REQUIRED", "true").strip().lower() in {"1", "true", "yes", "on"}:
            raise HTTPException(status_code=503, detail="Audit persistence is unavailable") from exc


def _require_agent_operator(principal: Principal) -> None:
    if not (principal.is_group_admin or "agent-manager" in principal.roles):
        raise HTTPException(status_code=403, detail="Agent management permission is required")


def _live_audit(
    principal: Principal,
    company_id: str,
    correlation_id: str,
    event_type: str,
    operation: str,
    decision: str,
) -> None:
    global _audit_store
    try:
        if _audit_store is None:
            _audit_store = AuditStore.from_environment()
        _audit_store.append(
            AuditEvent(
                event_type=event_type,
                actor_subject=principal.subject,
                company_id=company_id,
                correlation_id=correlation_id,
                decision=decision,
                metadata={"source": "paperclip", "operation": operation},
            )
        )
    except Exception as exc:
        if os.environ.get("EAW_AUDIT_REQUIRED", "true").strip().lower() in {"1", "true", "yes", "on"}:
            raise HTTPException(status_code=503, detail="Audit persistence is unavailable") from exc


def _idempotency_key(value: str | None) -> str:
    if not value or not value.strip() or len(value.strip()) > 200:
        raise HTTPException(status_code=400, detail="Idempotency-Key is required and must be at most 200 characters")
    return value.strip()


def _request_hash(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _check_idempotency(
    key: str,
    principal: Principal,
    company_id: str,
    request_hash: str,
) -> dict | None:
    global _audit_store
    try:
        if _audit_store is None:
            _audit_store = AuditStore.from_environment()
        previous = _audit_store.get_idempotent(key, principal.subject, company_id)
        if previous is None:
            return None
        if previous[0] != request_hash:
            raise HTTPException(status_code=409, detail="Idempotency-Key was already used with a different request")
        return previous[1]
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Idempotency persistence is unavailable") from exc


def _store_idempotency(
    key: str,
    principal: Principal,
    company_id: str,
    request_hash: str,
    response: dict,
) -> None:
    global _audit_store
    try:
        if _audit_store is None:
            _audit_store = AuditStore.from_environment()
        _audit_store.put_idempotent(key, principal.subject, company_id, request_hash, response)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Idempotency persistence is unavailable") from exc


def _live_items_envelope(items: list[dict]) -> dict:
    return {
        "mode": "live",
        "source": {"name": "paperclip", "id": "company-scoped-agent-roster"},
        "integrations": {
            name: {
                "status": "ready" if name == "paperclip" else "not_configured",
                "reason": "Verified live integration" if name == "paperclip" else "Not required for this read",
            }
            for name in INTEGRATION_NAMES
        },
        "data": {"items": items, "total": len(items)},
    }


@app.get("/api/v1/health")
def health() -> dict:
    """Public health check exposes integration state, never configuration values."""
    demo = _demo_enabled()
    return _envelope({"status": "ok" if demo else "degraded"}, demo=demo)


@app.get("/api/v1/dashboard")
def dashboard(company_id: str | None = None, principal: Principal = Depends(_principal)) -> dict:
    _require_demo_mode()
    scope = _company_scope(company_id, principal)
    _company_record(scope)
    agents = [agent for agent in _DEMO_AGENTS if agent["company_id"] == scope]
    tasks = [task for task in _DEMO_TASKS if task["company_id"] == scope]
    approvals = [item for item in _DEMO_APPROVALS.values() if item["company_id"] == scope]
    metrics = [
        {"key": "agent_templates", "label": "Agent templates", "value": len(agents)},
        {
            "key": "agents_deployed",
            "label": "Agents deployed",
            "value": sum(agent["deployment_status"] == "deployed" for agent in agents),
        },
        {
            "key": "pending_approval_simulations",
            "label": "Pending approval simulations",
            "value": sum(item["status"] == "pending" for item in approvals),
        },
        {"key": "illustrative_tasks", "label": "Illustrative tasks", "value": len(tasks)},
    ]
    return _envelope(
        {
            "metrics": metrics,
            "summary": "Synthetic, company-scoped data. No live Paperclip records are loaded.",
            "activity": deepcopy(_DEMO_AUDIT),
            "notices": [
                {
                    "id": "demo-notice-001",
                    "title": "Demo mode: agent templates are not deployed.",
                    "status": "simulated",
                    "demo": True,
                }
            ],
            "autonomy": "advisory_only",
        }
    )


@app.get("/api/v1/companies")
def companies(company_id: str | None = None, principal: Principal = Depends(_principal)) -> dict:
    _require_demo_mode()
    scope = _company_scope(company_id, principal)
    # Do not expose other sample tenants merely because they are in a shared config file.
    scoped = [item for item in _DEMO_COMPANIES if item["id"] == scope]
    return _items_envelope(scoped, scope)


@app.get("/api/v1/agents")
def agents(
    company_id: str | None = None,
    principal: Principal = Depends(_principal),
    correlation_id: str | None = Header(default=None, alias="X-Correlation-ID"),
) -> dict:
    if not _demo_enabled():
        scope = _company_scope(company_id, principal)
        try:
            live_agents = _live_paperclip(scope).list_agents()
        except PaperclipContractError as exc:
            raise HTTPException(status_code=503, detail="Live Paperclip agent roster is unavailable") from exc
        _audit_live_read(principal, scope, correlation_id or "api-agents-read")
        return _live_items_envelope(live_agents)
    scope = _company_scope(company_id, principal)
    return _items_envelope(_DEMO_AGENTS, scope)


@app.post("/api/v1/agents")
def create_agent(
    request: AgentCreateRequest,
    company_id: str | None = None,
    principal: Principal = Depends(_principal),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    correlation_id: str | None = Header(default=None, alias="X-Correlation-ID"),
) -> dict:
    if _demo_enabled():
        raise HTTPException(status_code=503, detail="Agent creation is unavailable in Demo mode")
    _require_agent_operator(principal)
    scope = _company_scope(company_id, principal)
    key = _idempotency_key(idempotency_key)
    payload = request.model_dump(exclude={"confirmation"})
    request_hash = _request_hash({"operation": "create_agent", "company_id": scope, "payload": payload})
    previous = _check_idempotency(key, principal, scope, request_hash)
    if previous is not None:
        return previous
    correlation = correlation_id or "api-agent-create"
    _live_audit(principal, scope, correlation, "api.agents.create.requested", "create_agent", "allowed")
    try:
        created = _live_paperclip(scope).create_agent(payload)
    except PaperclipContractError as exc:
        _live_audit(principal, scope, correlation, "api.agents.create.failed", "create_agent", "denied")
        raise HTTPException(status_code=503, detail="Live Paperclip agent creation failed") from exc
    response = _live_items_envelope([created])
    _live_audit(principal, scope, correlation, "api.agents.create.completed", "create_agent", "allowed")
    _store_idempotency(key, principal, scope, request_hash, response)
    return response


@app.post("/api/v1/agents/{agent_id}/pause")
def pause_agent(
    agent_id: str,
    request: AgentPauseRequest,
    company_id: str | None = None,
    principal: Principal = Depends(_principal),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    correlation_id: str | None = Header(default=None, alias="X-Correlation-ID"),
) -> dict:
    if _demo_enabled():
        raise HTTPException(status_code=503, detail="Agent pause is unavailable in Demo mode")
    _require_agent_operator(principal)
    scope = _company_scope(company_id, principal)
    key = _idempotency_key(idempotency_key)
    request_hash = _request_hash({"operation": "pause_agent", "company_id": scope, "agent_id": agent_id})
    previous = _check_idempotency(key, principal, scope, request_hash)
    if previous is not None:
        return previous
    correlation = correlation_id or "api-agent-pause"
    _live_audit(principal, scope, correlation, "api.agents.pause.requested", "pause_agent", "allowed")
    try:
        paused = _live_paperclip(scope).pause_agent(agent_id)
    except PaperclipContractError as exc:
        _live_audit(principal, scope, correlation, "api.agents.pause.failed", "pause_agent", "denied")
        raise HTTPException(status_code=503, detail="Live Paperclip agent pause failed") from exc
    response = _live_items_envelope([paused])
    _live_audit(principal, scope, correlation, "api.agents.pause.completed", "pause_agent", "allowed")
    _store_idempotency(key, principal, scope, request_hash, response)
    return response


@app.get("/api/v1/tasks")
def tasks(company_id: str | None = None, principal: Principal = Depends(_principal)) -> dict:
    _require_demo_mode()
    scope = _company_scope(company_id, principal)
    return _items_envelope(_DEMO_TASKS, scope)


@app.get("/api/v1/approvals")
def approvals(company_id: str | None = None, principal: Principal = Depends(_principal)) -> dict:
    _require_demo_mode()
    scope = _company_scope(company_id, principal)
    return _items_envelope(list(_DEMO_APPROVALS.values()), scope)


@app.post("/api/v1/approvals/{approval_id}/decision")
def approval_decision(
    approval_id: str,
    request: ApprovalDecisionRequest,
    company_id: str | None = None,
    principal: Principal = Depends(_principal),
) -> dict:
    _require_demo_mode()
    scope = _company_scope(company_id, principal)
    record = _DEMO_APPROVALS.get(approval_id)
    if record is None or record.get("company_id") != scope:
        raise HTTPException(status_code=404, detail="Approval not found.")
    if record["status"] != "pending":
        raise HTTPException(status_code=409, detail="Approval has already been decided.")

    # Simulation only: mutate process memory. Do not call Paperclip, Runner, or any executor.
    record["status"] = "approved" if request.decision == "approve" else "rejected"
    record["decision_by"] = DEMO_ACTOR
    record["decision_at"] = datetime.now(timezone.utc).isoformat()
    record["simulation_only"] = True
    _DEMO_AUDIT.append(
        {
            "id": f"demo-audit-{len(_DEMO_AUDIT) + 1:03d}",
            "company_id": scope,
            "event": f"approval_{record['status']}_simulated",
            "actor": DEMO_ACTOR,
            "approval_id": approval_id,
            "simulation_only": True,
            "demo": True,
            "data_classification": "synthetic_demo",
            "execution_performed": False,
        }
    )
    return _envelope(
        {
            "id": approval_id,
            "status": record["status"],
            "actor": DEMO_ACTOR,
            "simulation_only": True,
            "execution_performed": False,
        }
    )


@app.get("/api/v1/audit")
def audit(company_id: str | None = None, principal: Principal = Depends(_principal)) -> dict:
    _require_demo_mode()
    scope = _company_scope(company_id, principal)
    return _items_envelope(_DEMO_AUDIT, scope)


def _reset_demo_state_for_tests() -> None:
    """Restore deterministic in-process demo fixtures; not exposed as an API route."""
    _DEMO_APPROVALS.clear()
    _DEMO_APPROVALS.update({item["id"]: item for item in deepcopy(_INITIAL_APPROVALS)})
    _DEMO_AUDIT.clear()
    _DEMO_AUDIT.append(
        {
            "id": "demo-audit-001",
            "company_id": DEMO_COMPANY_ID,
            "event": "demo_dataset_initialized",
            "actor": "system",
            "simulation_only": True,
            "demo": True,
            "data_classification": "synthetic_demo",
        }
    )
    global _audit_store
    _audit_store = None
