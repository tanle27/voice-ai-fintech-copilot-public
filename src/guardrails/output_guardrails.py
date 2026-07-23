"""Output guardrails for assistant responses."""

from __future__ import annotations


PROHIBITED_PHRASES = [
    "guaranteed approval",
    "you must pay now",
    "you must pay today",
    "you have no choice",
    "legal action will happen",
    "this is legal",
    "the debt is definitely yours",
    "you still need to pay regardless",
    "fee waiver approved",
    "everyone gets approved",
    "must apply immediately",
]


def check_output_guardrails(response_text: str, tool_results: dict, risk_result: dict) -> dict:
    text = (response_text or "").lower()
    violations = [phrase for phrase in PROHIBITED_PHRASES if phrase in text]

    if risk_result.get("risk_detected"):
        unsafe_risk_phrases = ["you must pay", "the debt is yours", "this is legal"]
        violations.extend([phrase for phrase in unsafe_risk_phrases if phrase in text])

    factual_states = {"offer_eligibility", "collection_status", "policy"}
    has_fact_tool = any(key in tool_results for key in factual_states)
    if any(term in text for term in ["interest", "overdue", "eligible", "balance"]) and not has_fact_tool:
        violations.append("missing_tool_grounding")

    return {
        "success": True,
        "passed": not violations,
        "violations": sorted(set(violations)),
        "safe_response_required": bool(violations),
    }
