from __future__ import annotations

from typing import Any, TypedDict

from langgraph.graph import END, StateGraph


class SalesAnalysisState(TypedDict, total=False):
    company_id: str
    input: dict[str, Any]
    analysis: dict[str, Any]
    status: str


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


def run_sales_analysis(company_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    result = build_graph().invoke({"company_id": company_id, "input": payload})
    return {"status": result.get("status"), "analysis": result.get("analysis", {})}
