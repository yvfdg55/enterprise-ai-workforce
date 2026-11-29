from __future__ import annotations

from typing import Any, TypedDict

from langgraph.graph import END, StateGraph

from app.retrieval import QdrantRetriever
from app.workflows.retrieval_context import retrieve_for_workflow


class ExecutiveReportState(TypedDict, total=False):
    company_id: str
    input: dict[str, Any]
    report: dict[str, Any]
    status: str
    retrieved_documents: list[dict[str, Any]]


def consolidate_inputs(state: ExecutiveReportState) -> ExecutiveReportState:
    return {**state, "status": "consolidated"}


def prepare_report(state: ExecutiveReportState) -> ExecutiveReportState:
    payload = state.get("input", {})
    return {
        **state,
        "report": {
            "executive_summary": payload.get("executive_summary", ""),
            "kpis": payload.get("kpis", []),
            "highlights": payload.get("highlights", []),
            "risks": payload.get("risks", []),
            "decisions_required": payload.get("decisions_required", []),
            "sources": payload.get("sources", []),
        },
        "status": "draft_ready_for_review",
    }


def build_graph():
    graph = StateGraph(ExecutiveReportState)
    graph.add_node("consolidate", consolidate_inputs)
    graph.add_node("prepare_report", prepare_report)
    graph.set_entry_point("consolidate")
    graph.add_edge("consolidate", "prepare_report")
    graph.add_edge("prepare_report", END)
    return graph.compile()


def run_executive_report(
    company_id: str,
    payload: dict[str, Any],
    *,
    principal_kind: str = "company_agent",
    explicit_company_grants: set[str] | None = None,
    retriever: QdrantRetriever | None = None,
) -> dict[str, Any]:
    retrieved = retrieve_for_workflow(
        "executive-report",
        company_id,
        payload,
        principal_kind=principal_kind,
        explicit_company_grants=explicit_company_grants or set(),
        retriever=retriever,
    )
    result = build_graph().invoke(
        {"company_id": company_id, "input": payload, "retrieved_documents": retrieved}
    )
    return {
        "status": result.get("status"),
        "report": result.get("report", {}),
        "retrieved_documents": result.get("retrieved_documents", []),
    }
