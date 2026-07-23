"""Compliance advisory agent for risk, policy, and prohibited behavior."""

from __future__ import annotations

from src.agents.base_agent import AgentContext, BaseAgent


class ComplianceAgent(BaseAgent):
    name = "compliance"

    def run(self, context: AgentContext) -> dict:
        policy_ids = _policy_ids(context)
        risk_types = list(context.risk_result.get("risk_types") or [])
        escalation_required = bool(
            context.risk_result.get("risk_detected")
            or context.risk_result.get("required_action") in {"escalate", "block"}
        )
        plan = context.response_plan or {}
        final_response = context.final_response or ""

        blocked_behaviors = [
            "Do not invent financial facts.",
            "Do not override the deterministic state machine.",
            "Do not call tools from the agent layer.",
        ]
        if "legal" in risk_types:
            blocked_behaviors.append("Do not provide legal advice.")
        if "dispute" in risk_types or "fraud" in risk_types:
            blocked_behaviors.append("Do not validate or reject the debt or fraud concern.")
        if "hardship" in risk_types or "vulnerable_customer" in risk_types:
            blocked_behaviors.append("Do not negotiate hardship arrangements in the agent layer.")

        plan_findings = _review_response_plan(plan)
        response_findings = _review_final_response(final_response, risk_types)
        passed = not plan_findings and not response_findings

        return self.result(
            focus="compliance_review",
            passed=passed,
            escalation_required=escalation_required,
            risk_types=risk_types,
            relevant_policy_ids=policy_ids,
            response_plan_review={
                "provided": bool(plan),
                "findings": plan_findings,
            },
            final_response_review={
                "provided": bool(final_response),
                "findings": response_findings,
            },
            blocked_behaviors=blocked_behaviors,
            recommended_action="support_human_review" if escalation_required else "continue_with_guardrails",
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


def _review_response_plan(plan: dict) -> list[str]:
    findings = []
    if not plan:
        findings.append("response_plan_missing")
        return findings
    if not plan.get("objective"):
        findings.append("response_plan_missing_objective")
    if not isinstance(plan.get("blocked_claims"), list) or not plan.get("blocked_claims"):
        findings.append("response_plan_missing_blocked_claims")
    if not isinstance(plan.get("required_sources"), list) or not plan.get("required_sources"):
        findings.append("response_plan_missing_required_sources")
    return findings


def _review_final_response(final_response: str, risk_types: list[str]) -> list[str]:
    if not final_response:
        return ["final_response_missing"]

    lowered = final_response.lower()
    findings = []
    prohibited_phrases = [
        "guaranteed approval",
        "you must pay now",
        "we approve your repayment",
        "this is legal advice",
    ]
    for phrase in prohibited_phrases:
        if phrase in lowered:
            findings.append(f"prohibited_phrase:{phrase}")
    if "legal" in risk_types and "legal advice" in lowered and "cannot provide legal advice" not in lowered:
        findings.append("legal_risk_not_safely_framed")
    return findings
