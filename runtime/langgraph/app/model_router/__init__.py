from __future__ import annotations

import os


ROUTES = {
    "financial_analysis": "local",
    "hr_personal_data": "local",
    "legal_documents": "local",
    "general_research": "cloud_openai",
    "content_drafting": "cloud_anthropic",
    "summarization": "local",
}


def route_for_task(task_type: str) -> dict[str, str | bool]:
    provider = ROUTES.get(task_type, "local")
    return {
        "task_type": task_type,
        "provider": provider,
        "base_url": os.getenv("OLLAMA_BASE_URL", "http://ollama:11434/v1") if provider == "local" else "managed-provider",
        "cloud_fallback": provider not in {"local"} and task_type not in {"financial_analysis", "hr_personal_data", "legal_documents"},
    }
