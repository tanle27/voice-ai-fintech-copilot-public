"""Summary advisory agent based on structured memory and tool outputs."""

from __future__ import annotations

from src.agents.base_agent import AgentContext, BaseAgent


class SummaryAgent(BaseAgent):
    name = "summary"

    def run(self, context: AgentContext) -> dict:
        summary = context.tool_results.get("call_summary", {})
        points = list(context.memory.get("summary_points") or [])[-4:]
        response_plan = {
            "use_case": "summary",
            "objective": "Summarize only facts present in memory and approved tool outputs.",
            "allowed_claims": [
                "Use recent memory points.",
                "Use generated call summary when available.",
                "Mention escalation only when deterministic risk or ticket data supports it.",
            ],
            "blocked_claims": [
                "Do not add facts missing from memory or tool outputs.",
                "Do not include legal conclusions.",
                "Do not state repayment or offer approval unless present in tools.",
            ],
            "required_sources": ["memory", "call_summary", "risk_result"],
            "policy_ids": [],
        }
        return self.result(
            focus="summary_planning",
            response_plan=response_plan,
            summary_available=bool(summary.get("success")),
            structured_summary=summary.get("summary", ""),
            memory_points=points,
            risk_flags=list(context.memory.get("risk_flags") or []),
            blocked_claims=response_plan["blocked_claims"],
        )
