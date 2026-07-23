"""Base classes and helpers for advisory agents."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


FORBIDDEN_AGENT_KEYS = {
    "new_state",
    "state_transition",
    "tool_call",
    "tool_calls",
    "approve_offer",
    "approve_repayment",
    "approved_repayment",
    "legal_conclusion",
    "debt_validated",
}


@dataclass(frozen=True)
class AgentContext:
    conversation_id: str
    customer_id: str
    user_message: str
    previous_state: str
    current_state: str
    intent_result: dict
    use_case: str
    tool_results: dict
    risk_result: dict
    nba_result: dict
    memory: dict
    retrieved_policies: dict
    response_plan: dict | None = None
    final_response: str | None = None


class BaseAgent:
    name = "base"

    def run(self, context: AgentContext) -> dict:
        raise NotImplementedError

    def result(self, *, status: str = "success", **payload: Any) -> dict:
        clean_payload = self._remove_forbidden_keys(payload)
        return {
            "agent": self.name,
            "status": status,
            **clean_payload,
        }

    def _remove_forbidden_keys(self, payload: dict) -> dict:
        return {key: value for key, value in payload.items() if key not in FORBIDDEN_AGENT_KEYS}


def safe_agent_run(agent: BaseAgent, context: AgentContext) -> dict:
    try:
        result = agent.run(context)
        if not isinstance(result, dict):
            return agent.result(status="failed", error_code="INVALID_AGENT_RESULT")
        forbidden_present = _forbidden_keys_in_payload(result)
        if forbidden_present:
            return agent.result(
                status="failed",
                error_code="FORBIDDEN_AGENT_OUTPUT",
                forbidden_keys=forbidden_present,
            )
        return result
    except Exception as exc:
        return agent.result(status="failed", error_code="AGENT_ERROR", message=str(exc))


def _forbidden_keys_in_payload(payload: Any, prefix: str = "") -> list[str]:
    if isinstance(payload, dict):
        found = []
        for key, value in payload.items():
            path = f"{prefix}.{key}" if prefix else key
            if key in FORBIDDEN_AGENT_KEYS:
                found.append(path)
            found.extend(_forbidden_keys_in_payload(value, path))
        return sorted(set(found))
    if isinstance(payload, list):
        found = []
        for index, item in enumerate(payload):
            found.extend(_forbidden_keys_in_payload(item, f"{prefix}[{index}]"))
        return sorted(set(found))
    return []
