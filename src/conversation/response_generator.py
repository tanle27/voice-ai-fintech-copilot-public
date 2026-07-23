"""Rule-based response generation for the MVP."""

from __future__ import annotations

from src.conversation import states


def generate_safe_fallback(reason: str) -> str:
    return (
        "I cannot safely continue with that response. "
        f"{reason} I will keep the conversation within the approved synthetic demo flow."
    )


def generate_response(
    state: str,
    intent: str,
    tool_results: dict,
    risk_result: dict,
    nba_result: dict,
    memory: dict | None = None,
) -> str:
    memory = memory or {}
    if risk_result.get("risk_detected") or state == states.HUMAN_ESCALATION:
        return _escalation_response(risk_result)

    if state == states.GREETING:
        return "Hello. I can help review available synthetic offer or payment information in this demo, using only approved tool results."
    if state == states.NEEDS_DISCOVERY:
        return _needs_discovery_response(intent)
    if state == states.ELIGIBILITY_CHECK:
        return _eligibility_response(tool_results)
    if state == states.OFFER_EXPLANATION:
        return _offer_explanation_response(tool_results, memory, intent)
    if state == states.OBJECTION_HANDLING:
        return _objection_response(intent)
    if state == states.CONSENT_CAPTURE:
        return "Thank you. I have recorded that you would like to continue exploring the synthetic offer. No formal application has been submitted or approved."
    if state == states.LIGHT_IDENTITY_CHECK:
        return _light_identity_response(tool_results, memory)
    if state == states.COLLECTION_REMINDER:
        return _collection_reminder_response(tool_results, memory)
    if state == states.REASON_COLLECTION:
        return _reason_collection_response(memory, intent)
    if state == states.REPAYMENT_OPTION:
        return _repayment_option_response(memory, intent)
    if state == states.COMMITMENT_CAPTURE:
        return _commitment_response(memory)
    if state == states.SUMMARY:
        return _summary_response(tool_results, memory)
    return nba_result.get("message_guidance") or "I can help within the approved synthetic fintech copilot flow."


def _escalation_response(risk_result: dict) -> str:
    risk_types = set(risk_result.get("risk_types", []))
    if "legal" in risk_types:
        return "I cannot provide legal advice. I will prepare this for an appropriate specialist to review."
    if "privacy" in risk_types:
        return "I can route this contact or privacy concern for human review. I will not continue a sales or collections discussion in this demo flow."
    if "dispute" in risk_types:
        return "Thank you for raising that concern. I cannot verify or reject a dispute in this demo, so I will prepare it for specialist review."
    if "fraud" in risk_types:
        return "Thank you for raising this fraud concern. I cannot verify it in this demo, so I will prepare the information for specialist review."
    if "complaint" in risk_types:
        return "I understand that you want to raise a complaint. I will prepare this for human review instead of continuing the normal flow."
    if "hardship" in risk_types or "vulnerable_customer" in risk_types:
        return "Thank you for sharing your situation. A specialist should review this before any normal payment or offer discussion continues."
    if "human_request" in risk_types:
        return "I can prepare this conversation for a human specialist to review."
    return "Your situation may require review by a human specialist, so I will prepare the information for human review."


def _needs_discovery_response(intent: str) -> str:
    if intent == "sales_objection":
        return "I hear the concern. Before discussing pricing or suitability, I need to check the available synthetic profile and offer information."
    if intent == "customer_interest":
        return "I can help with next steps after checking the available synthetic offer information. No application is submitted at this stage."
    if intent == "offer_terms_query":
        return "I can explain terms after checking whether there is an eligible synthetic offer for this customer profile."
    return "Thank you for sharing that. I will review the available synthetic profile information before discussing any offer."


def _eligibility_response(tool_results: dict) -> str:
    offer = tool_results.get("offer_eligibility", {})
    if offer.get("success") and offer.get("eligibility_status") == "eligible":
        first_offer = offer["offers"][0]
        return (
            f"Based on the available synthetic profile information, there is an eligible offer: "
            f"{first_offer['offer_name']}. I can explain the amount, tenor, estimated payment, and disclosure next."
        )
    if offer.get("eligibility_status") == "review_required":
        return "This synthetic offer requires human review before it can be discussed as available. I cannot treat it as approved."
    return "No eligible offer is available for this synthetic customer profile. I will not invent an alternative offer."


def _offer_explanation_response(tool_results: dict, memory: dict, intent: str) -> str:
    first_offer = _selected_offer(tool_results, memory)
    if not first_offer:
        return "I can only explain an offer after eligibility has been checked with the synthetic data."

    name = first_offer["offer_name"]
    amount = _format_amount(first_offer.get("max_amount"))
    tenor = first_offer.get("tenor_months")
    rate = first_offer.get("interest_rate_annual")
    payment = _format_amount(first_offer.get("monthly_payment_estimate"))
    disclosure = first_offer.get("required_disclosure_id")

    if intent == "disclosure_question":
        return f"The required synthetic disclosure for this offer is {disclosure}. A human representative would normally confirm final terms."
    if intent == "offer_terms_query":
        return f"For {name}, the synthetic terms show a maximum amount of {amount}, tenor of {tenor} months, annual interest rate of {rate}, and estimated monthly payment of {payment}."
    if intent == "customer_interest":
        return f"The available synthetic offer is {name}. I can record interest next, but this does not submit or approve an application."
    return f"The available synthetic offer is {name}: maximum amount {amount}, tenor {tenor} months, annual interest rate {rate}, and estimated monthly payment {payment}. Final eligibility would normally be confirmed by a human representative."


def _objection_response(intent: str) -> str:
    if intent == "decline_offer":
        return "I understand. I will stop discussing this offer, and no application has been submitted."
    if intent == "offer_terms_query":
        return "You can review the synthetic terms without pressure. A human representative would normally confirm whether the offer fits your needs."
    return "I understand your concern. You can review the available synthetic information without pressure and decide whether the offer meets your needs."


def _light_identity_response(tool_results: dict, memory: dict) -> str:
    status = _collection_status(tool_results, memory)
    if status.get("success"):
        return (
            "I can review the selected synthetic account. The account has an overdue amount recorded, "
            f"and I can provide the exact amount and days past due from the approved data."
        )
    return "I can provide information associated with the selected synthetic account profile when collection data is available."


def _collection_reminder_response(tool_results: dict, memory: dict) -> str:
    status = _collection_status(tool_results, memory)
    if status.get("success"):
        return (
            f"The exact overdue amount shown in the synthetic account data is {_format_amount(status['overdue_amount'])}. "
            f"The account is {status.get('dpd_days')} days past due. I can explain options, but I cannot approve a repayment change here."
        )
    return "I can provide information associated with the selected synthetic account profile when collection data is available."


def _reason_collection_response(memory: dict, intent: str) -> str:
    status = memory.get("latest_collection_status", {})
    if intent == "repayment_option_query":
        if status.get("success"):
            return (
                f"I understand you are asking about timing or partial payment. The synthetic account shows "
                f"{_format_amount(status['overdue_amount'])} overdue; any extension, waiver, or partial-payment arrangement would need human confirmation."
            )
        return "I can discuss timing or partial-payment information only when collection data is available."
    if status.get("success"):
        return (
            f"Thank you for explaining. I will keep this respectful and factual: the synthetic account shows "
            f"{_format_amount(status['overdue_amount'])} overdue."
        )
    return "Thank you for explaining the situation. I can review the available account information and keep the discussion respectful."


def _repayment_option_response(memory: dict, intent: str) -> str:
    status = memory.get("latest_collection_status", {})
    amount_text = f" for the {_format_amount(status.get('overdue_amount'))} overdue amount" if status.get("success") else ""
    if intent == "payment_commitment":
        return f"I can note your stated payment intention{amount_text}, but this demo does not confirm a repayment arrangement."
    return f"Based on the available account information{amount_text}, a human specialist may be required to confirm any repayment change, extension, waiver, or partial payment arrangement."


def _commitment_response(memory: dict) -> str:
    commitment = memory.get("customer_commitment")
    if commitment:
        return f"Thank you. I have noted your stated payment intention: {_clean_sentence(commitment)}. This is not a confirmed repayment arrangement in the demo."
    return "Thank you. I have noted your intended payment commitment based on the information provided during this conversation."


def _summary_response(tool_results: dict, memory: dict) -> str:
    summary = tool_results.get("call_summary", {})
    if summary.get("success"):
        points = _unique_recent_points(memory.get("summary_points") or [])
        if points:
            return "Summary: " + " ".join(points[-3:])
        return summary["summary"]
    return "Today we reviewed the available synthetic account information and noted the next action."


def _selected_offer(tool_results: dict, memory: dict) -> dict | None:
    offer = tool_results.get("offer_eligibility", {})
    if offer.get("success") and offer.get("offers"):
        return offer["offers"][0]
    selected = memory.get("selected_offer")
    return selected if isinstance(selected, dict) and selected else None


def _collection_status(tool_results: dict, memory: dict) -> dict:
    return tool_results.get("collection_status", {}) or memory.get("latest_collection_status", {})


def _clean_sentence(text: str) -> str:
    return str(text).strip().rstrip(".!?")


def _format_amount(value: object) -> str:
    if value is None or value == "":
        return "the available amount"
    try:
        return f"{int(float(value)):,}"
    except (TypeError, ValueError):
        return str(value)


def _unique_recent_points(points: list[str]) -> list[str]:
    seen = set()
    unique = []
    for point in reversed(points):
        if point and point not in seen:
            seen.add(point)
            unique.append(point)
    return list(reversed(unique))
