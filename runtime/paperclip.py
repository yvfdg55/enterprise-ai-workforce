"""Strict Paperclip API adapter used by bootstrap and workflow integrations."""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Callable

import requests


class PaperclipContractError(RuntimeError):
    """Raised when Paperclip returns an unexpected or unsafe response."""


@dataclass
class PaperclipClient:
    base_url: str
    token: str
    company_id: str
    timeout_seconds: float = 15.0
    max_retries: int = 2
    request: Callable[..., Any] = requests.request

    def __post_init__(self) -> None:
        self.base_url = self.base_url.rstrip("/")
        if not self.base_url.startswith(("http://", "https://")):
            raise ValueError("Paperclip URL must use HTTP or HTTPS")
        if not self.token or not self.company_id:
            raise ValueError("Paperclip token and company ID are required")

    @property
    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"}

    def _call(self, method: str, path: str, *, json: dict[str, Any] | None = None) -> Any:
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                response = self.request(
                    method,
                    f"{self.base_url}{path}",
                    headers=self._headers,
                    json=json,
                    timeout=self.timeout_seconds,
                )
                if response.status_code in {502, 503, 504} and attempt < self.max_retries:
                    time.sleep(0.25 * (2**attempt))
                    continue
                response.raise_for_status()
                try:
                    return response.json()
                except ValueError as exc:
                    raise PaperclipContractError("Paperclip returned non-JSON data") from exc
            except (requests.RequestException, PaperclipContractError) as exc:
                last_error = exc
                if isinstance(exc, PaperclipContractError) or attempt >= self.max_retries:
                    break
                time.sleep(0.25 * (2**attempt))
        raise PaperclipContractError("Paperclip request failed") from last_error

    def list_agents(self) -> list[dict[str, Any]]:
        result = self._call("GET", f"/api/companies/{self.company_id}/agents")
        agents = result if isinstance(result, list) else result.get("agents") if isinstance(result, dict) else None
        if not isinstance(agents, list) or not all(isinstance(agent, dict) for agent in agents):
            raise PaperclipContractError("Paperclip agent roster contract is invalid")
        return agents

    def create_agent(self, payload: dict[str, Any]) -> dict[str, Any]:
        result = self._call("POST", f"/api/companies/{self.company_id}/agents", json=payload)
        agent = result.get("agent", result) if isinstance(result, dict) else None
        if not isinstance(agent, dict) or not agent.get("id"):
            raise PaperclipContractError("Paperclip create-agent response lacks an ID")
        return agent

    def pause_agent(self, agent_id: str) -> dict[str, Any]:
        result = self._call("POST", f"/api/agents/{agent_id}/pause", json={})
        agent = result.get("agent", result) if isinstance(result, dict) else None
        if not isinstance(agent, dict) or agent.get("status") != "paused":
            raise PaperclipContractError("Paperclip did not confirm paused status")
        return agent
