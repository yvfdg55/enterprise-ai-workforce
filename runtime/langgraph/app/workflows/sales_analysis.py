from __future__ import annotations

from typing import Any, TypedDict

from langgraph.graph import END, StateGraph

from app.retrieval import QdrantRetriever
from app.workflows.retrieval_context import retrieve_for_workflow


class SalesAnalysisState(TypedDict, total=False):
    company_id: str
    input: dict[str, Any]
    analysis: dict[str, Any]
    status: str
    retrieved_documents: list[dict[str, Any]]


def prepare_sales_data(state: SalesAnalysisState) -> SalesAnalysisState:
    return {**state, "status": "data_prepared"}


def analyze_sales_data(state: SalesAnalysisState) -> SalesAnalysisState:
    payload = state.get("input", {})
    return {
        **state,
        "analysis": {
            "pipeline_summary": payload.get("pipeline_summary", {}),
            "conversion_indicators": payload.get("conversion_indicators", []),
            "forecast": payload.get("forecast", {}),
            "risks": payload.get("risks", []),
            "recommendations": payload.get("recommendations", []),
            "sources": payload.get("sources", []),
        },
        "status": "analyzed",
    }


def build_graph():
    graph = StateGraph(SalesAnalysisState)
    graph.add_node("prepare_data", prepare_sales_data)
    graph.add_node("analyze", analyze_sales_data)
    graph.set_entry_point("prepare_data")
    graph.add_edge("prepare_data", "analyze")
    graph.add_edge("analyze", END)
    return graph.compile()


def run_sales_analysis(
    company_id: str,
    payload: dict[str, Any],
    *,
    principal_kind: str = "company_agent",
    explicit_company_grants: set[str] | None = None,
    retriever: QdrantRetriever | None = None,
) -> dict[str, Any]:
    retrieved = retrieve_for_workflow(
        "sales-analysis",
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
