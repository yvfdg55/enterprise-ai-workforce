from __future__ import annotations

from typing import Any, TypedDict

from langgraph.graph import END, StateGraph

from app.retrieval import QdrantRetriever
from app.workflows.retrieval_context import retrieve_for_workflow


class FinancialReviewState(TypedDict, total=False):
    company_id: str
    input: dict[str, Any]
    analysis: dict[str, Any]
    status: str
    retrieved_documents: list[dict[str, Any]]


def collect_financial_data(state: FinancialReviewState) -> FinancialReviewState:
    return {**state, "status": "data_collected"}


def analyze_financial_data(state: FinancialReviewState) -> FinancialReviewState:
    payload = state.get("input", {})
    return {
        **state,
        "analysis": {
            "executive_summary": "Financial review prepared for human review.",
            "financial_indicators": payload.get("financial_indicators", []),
            "anomalies": payload.get("anomalies", []),
            "risks": payload.get("risks", []),
            "recommendations": payload.get("recommendations", []),
            "sources": payload.get("sources", []),
        },
        "status": "analyzed",
    }


def build_graph():
    graph = StateGraph(FinancialReviewState)
    graph.add_node("collect_data", collect_financial_data)
    graph.add_node("analyze", analyze_financial_data)
    graph.set_entry_point("collect_data")
    graph.add_edge("collect_data", "analyze")
    graph.add_edge("analyze", END)
    return graph.compile()


def run_financial_review(
    company_id: str,
    payload: dict[str, Any],
    *,
    principal_kind: str = "company_agent",
    explicit_company_grants: set[str] | None = None,
    retriever: QdrantRetriever | None = None,
) -> dict[str, Any]:
    retrieved = retrieve_for_workflow(
        "financial-review",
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
        "analysis": result.get("analysis", {}),
        "retrieved_documents": result.get("retrieved_documents", []),
    }
