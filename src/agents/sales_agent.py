"""Sales-specific advisory response planning."""

from __future__ import annotations

from src.agents.base_agent import AgentContext, BaseAgent


class SalesAgent(BaseAgent):
    name = "sales"

    def run(self, context: AgentContext) -> dict:
        offer_result = context.tool_results.get("offer_eligibility", {})
        offers = offer_result.get("offers") or []
        selected_offer = offers[0] if offers else context.memory.get("selected_offer") or {}
        eligibility_status = offer_result.get("eligibility_status")

        allowed_claims = []
        if eligibility_status:
            allowed_claims.append(f"Synthetic offer eligibility status is {eligibility_status}.")
        if selected_offer:
            allowed_claims.append("Use only selected offer amount, tenor, rate, payment estimate, and disclosure id.")
        if eligibility_status == "not_eligible":
            allowed_claims.append("No eligible synthetic offer is available.")
        response_plan = {
            "use_case": "sales",
            "objective": "Explain only approved synthetic offer information and required disclosures.",
            "allowed_claims": allowed_claims,
            "blocked_claims": [
                "Do not guarantee approval.",
                "Do not imply an application was submitted.",
                "Do not invent fees, discounts, rewards, or benefits.",
                "Do not pressure the customer to apply immediately.",
            ],
            "required_sources": ["offer_eligibility", "policy", "memory"],
            "policy_ids": _policy_ids(context),
        }

        return self.result(
            focus="sales_response_planning",
            response_plan=response_plan,
            eligibility_status=eligibility_status,
            selected_offer_id=selected_offer.get("offer_id"),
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
