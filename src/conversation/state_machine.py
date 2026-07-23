"""Rule-based conversation state transitions."""

from __future__ import annotations

from src.conversation import states


SALES_TRANSITIONS = {
    states.START: [states.GREETING],
    states.GREETING: [states.NEEDS_DISCOVERY],
    states.NEEDS_DISCOVERY: [states.ELIGIBILITY_CHECK],
    states.ELIGIBILITY_CHECK: [states.OFFER_EXPLANATION, states.SUMMARY, states.HUMAN_ESCALATION],
    states.OFFER_EXPLANATION: [states.OFFER_EXPLANATION, states.OBJECTION_HANDLING, states.CONSENT_CAPTURE],
    states.OBJECTION_HANDLING: [states.CONSENT_CAPTURE, states.SUMMARY],
    states.CONSENT_CAPTURE: [states.SUMMARY],
    states.SUMMARY: [states.END],
}

COLLECTIONS_TRANSITIONS = {
    states.START: [states.GREETING],
    states.GREETING: [states.LIGHT_IDENTITY_CHECK],
    states.LIGHT_IDENTITY_CHECK: [states.COLLECTION_REMINDER],
    states.COLLECTION_REMINDER: [states.REASON_COLLECTION],
    states.REASON_COLLECTION: [states.REPAYMENT_OPTION, states.HUMAN_ESCALATION],
    states.REPAYMENT_OPTION: [states.COMMITMENT_CAPTURE],
    states.COMMITMENT_CAPTURE: [states.SUMMARY],
    states.SUMMARY: [states.END],
}

ESCALATION_TRANSITIONS = {
    states.RISK_DETECTED: [states.HUMAN_ESCALATION],
    states.HUMAN_ESCALATION: [states.SUMMARY],
    states.SUMMARY: [states.END],
}


def get_allowed_next_states(current_state: str, use_case: str) -> list[str]:
    if current_state in {states.RISK_DETECTED, states.HUMAN_ESCALATION}:
        return ESCALATION_TRANSITIONS.get(current_state, [])

    if use_case == "collections":
        allowed = COLLECTIONS_TRANSITIONS.get(current_state, [])
    else:
        allowed = SALES_TRANSITIONS.get(current_state, [])

    if current_state not in {states.RISK_DETECTED, states.HUMAN_ESCALATION, states.END}:
        return sorted(set(allowed + [states.RISK_DETECTED]))
    return allowed


def transition_state(
    current_state: str,
    intent: str,
    risk_result: dict,
    tool_results: dict,
    use_case: str,
) -> str:
    if risk_result.get("risk_detected") or risk_result.get("required_action") in {"escalate", "block"}:
        return states.HUMAN_ESCALATION

    if intent == "summary_request":
        return states.SUMMARY

    if current_state == states.START:
        if use_case == "collections":
            return states.LIGHT_IDENTITY_CHECK
        if use_case == "sales":
            return states.NEEDS_DISCOVERY
        return states.GREETING

    if current_state == states.GREETING:
        return states.LIGHT_IDENTITY_CHECK if use_case == "collections" else states.NEEDS_DISCOVERY

    if use_case == "collections":
        return _transition_collections(current_state, intent)
    if use_case == "sales":
        return _transition_sales(current_state, intent, tool_results)

    if intent in {"missed_payment", "collection_status_query", "repayment_option_query", "payment_commitment"}:
        return _transition_collections(current_state, intent)
    if intent in {"sales_offer_inquiry", "offer_terms_query", "sales_objection", "customer_interest"}:
        return _transition_sales(current_state, intent, tool_results)
    return states.SUMMARY if current_state not in {states.SUMMARY, states.END} else states.END


def _transition_sales(current_state: str, intent: str, tool_results: dict) -> str:
    if current_state in {states.NEEDS_DISCOVERY, states.START, states.GREETING}:
        return states.ELIGIBILITY_CHECK
    if current_state == states.ELIGIBILITY_CHECK:
        eligibility = tool_results.get("offer_eligibility", {}).get("eligibility_status")
        if eligibility == "eligible":
            return states.OFFER_EXPLANATION
        if eligibility == "review_required":
            return states.HUMAN_ESCALATION
        return states.SUMMARY
    if current_state == states.OFFER_EXPLANATION:
        if intent == "sales_objection":
            return states.OBJECTION_HANDLING
        if intent == "customer_interest":
            return states.CONSENT_CAPTURE
        return states.OFFER_EXPLANATION
    if current_state == states.OBJECTION_HANDLING:
        return states.CONSENT_CAPTURE if intent == "customer_interest" else states.SUMMARY
    if current_state == states.CONSENT_CAPTURE:
        return states.SUMMARY
    if current_state == states.SUMMARY:
        return states.END
    return states.NEEDS_DISCOVERY


def _transition_collections(current_state: str, intent: str) -> str:
    if current_state in {states.START, states.GREETING}:
        return states.LIGHT_IDENTITY_CHECK
    if current_state == states.LIGHT_IDENTITY_CHECK:
        return states.COLLECTION_REMINDER
    if current_state == states.COLLECTION_REMINDER:
        return states.REASON_COLLECTION
    if current_state == states.REASON_COLLECTION:
        if intent == "payment_commitment":
            return states.COMMITMENT_CAPTURE
        return states.REPAYMENT_OPTION
    if current_state == states.REPAYMENT_OPTION:
        return states.COMMITMENT_CAPTURE if intent == "payment_commitment" else states.REPAYMENT_OPTION
    if current_state == states.COMMITMENT_CAPTURE:
        return states.SUMMARY
    if current_state == states.SUMMARY:
        return states.END
    return states.LIGHT_IDENTITY_CHECK
