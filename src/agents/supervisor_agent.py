"""Supervisor agent that recommends a specialist route."""

from __future__ import annotations

from src.agents.base_agent import AgentContext, BaseAgent
from src.conversation import states


class SupervisorAgent(BaseAgent):
    name = "supervisor"

    def run(self, context: AgentContext) -> dict:
        if context.risk_result.get("risk_detected") or context.current_state == states.HUMAN_ESCALATION:
            specialist = "compliance"
            reason = "Risk or human escalation context is active."
        elif context.current_state == states.SUMMARY or context.intent_result.get("intent") == "summary_request":
            specialist = "summary"
            reason = "The deterministic state or intent is summary."
        elif context.use_case == "collections":
            specialist = "collections"
            reason = "The deterministic use case is collections."
        elif context.use_case == "sales":
            specialist = "sales"
            reason = "The deterministic use case is sales."
        elif context.current_state in states.COLLECTIONS_STATES and context.current_state != states.START:
            specialist = "collections"
            reason = "The deterministic state is in the collections flow."
        elif context.current_state in states.SALES_STATES and context.current_state != states.START:
            specialist = "sales"
            reason = "The deterministic state is in the sales flow."
        else:
            specialist = "compliance"
            reason = "The use case is unclear, so compliance review is safest."

        return self.result(
            specialist=specialist,
            route=[self.name, specialist, "compliance", "response"],
            handoff_reason=reason,
            deterministic_state=context.current_state,
            deterministic_intent=context.intent_result.get("intent", "unknown"),
        )
