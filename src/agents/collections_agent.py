"""Collections-specific advisory response planning."""

from __future__ import annotations

from src.agents.base_agent import AgentContext, BaseAgent


class CollectionsAgent(BaseAgent):
    name = "collections"

    def run(self, context: AgentContext) -> dict:
        status = context.tool_results.get("collection_status") or context.memory.get("latest_collection_status") or {}
        allowed_claims = []
        if status.get("success"):
            allowed_claims.append("Use overdue amount and days past due exactly as provided by collection status.")
        if context.memory.get("customer_commitment"):
            allowed_claims.append("Record customer payment commitment only as a stated intention.")
        response_plan = {
            "use_case": "collections",
            "objective": "Keep collections language factual, respectful, and limited to approved account data.",
            "allowed_claims": allowed_claims,
            "blocked_claims": [
                "Do not threaten or shame the customer.",
                "Do not say the customer must pay now.",
                "Do not approve repayment changes or waivers.",
                "Do not make legal claims.",
            ],
            "required_sources": ["collection_status", "policy", "memory"],
            "policy_ids": _policy_ids(context),
        }

        return self.result(
            focus="collections_response_planning",
            response_plan=response_plan,
            collection_status_available=bool(status.get("success")),
            overdue_amount=status.get("overdue_amount"),
            dpd_days=status.get("dpd_days"),
            allowed_claims=allowed_claims,
            blocked_claims=response_plan["blocked_claims"],
            relevant_policy_ids=_policy_ids(context),
        )


def _policy_ids(context: AgentContext) -> list[str]:
    policy_ids = []
    policy = context.tool_results.get("policy", {})
    if policy.get("policy_id"):
        policy_ids.append(policy["policy_id"])
    for chunk in context.retrieved_policies.get("retrieved_chunks") or []:
        if chunk.get("policy_id"):
            policy_ids.append(chunk["policy_id"])
    return sorted(set(policy_ids))
