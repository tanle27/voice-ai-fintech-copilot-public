from src.conversation import states
from src.conversation.intent_classifier import classify_intent
from src.conversation.state_machine import get_allowed_next_states, transition_state


def test_sales_flow_valid_transitions() -> None:
    assert transition_state(states.START, "sales_offer_inquiry", {}, {}, "sales") == states.NEEDS_DISCOVERY
    assert (
        transition_state(states.NEEDS_DISCOVERY, "sales_offer_inquiry", {}, {}, "sales")
        == states.ELIGIBILITY_CHECK
    )
    assert (
        transition_state(
            states.ELIGIBILITY_CHECK,
            "sales_offer_inquiry",
            {},
            {"offer_eligibility": {"eligibility_status": "eligible"}},
            "sales",
        )
        == states.OFFER_EXPLANATION
    )
    assert (
        transition_state(states.OFFER_EXPLANATION, "sales_objection", {}, {}, "sales")
        == states.OBJECTION_HANDLING
    )
    assert (
        transition_state(states.OBJECTION_HANDLING, "customer_interest", {}, {}, "sales")
        == states.CONSENT_CAPTURE
    )


def test_collections_flow_valid_transitions() -> None:
    assert transition_state(states.START, "missed_payment", {}, {}, "collections") == states.LIGHT_IDENTITY_CHECK
    assert (
        transition_state(states.LIGHT_IDENTITY_CHECK, "collection_status_query", {}, {}, "collections")
        == states.COLLECTION_REMINDER
    )
    assert (
        transition_state(states.COLLECTION_REMINDER, "missed_payment", {}, {}, "collections")
        == states.REASON_COLLECTION
    )
    assert (
        transition_state(states.REASON_COLLECTION, "repayment_option_query", {}, {}, "collections")
        == states.REPAYMENT_OPTION
    )
    assert (
        transition_state(states.REASON_COLLECTION, "payment_commitment", {}, {}, "collections")
        == states.COMMITMENT_CAPTURE
    )


def test_high_risk_interrupts_any_state() -> None:
    risk = {"risk_detected": True, "required_action": "escalate"}

    assert transition_state(states.OFFER_EXPLANATION, "legal_advice_request", risk, {}, "sales") == states.HUMAN_ESCALATION
    assert transition_state(states.REPAYMENT_OPTION, "hardship_claim", risk, {}, "collections") == states.HUMAN_ESCALATION


def test_allowed_next_states_include_risk_interrupt() -> None:
    allowed = get_allowed_next_states(states.OFFER_EXPLANATION, "sales")

    assert states.OBJECTION_HANDLING in allowed
    assert states.RISK_DETECTED in allowed


def test_rule_based_intent_classifier_detects_core_intents() -> None:
    assert classify_intent("Do I have any loan offer?")["intent"] == "sales_offer_inquiry"
    assert classify_intent("I forgot to pay this month")["intent"] == "missed_payment"
    assert classify_intent("Is this legal?")["intent"] == "legal_advice_request"
