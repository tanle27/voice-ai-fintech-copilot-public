import pandas as pd

from src.conversation import states
from src.conversation.orchestrator import handle_user_message


FOUR_TURN_SALES_SCRIPT = [
    "Do I have any loan offer available?",
    "What are the terms and monthly payment?",
    "Can you explain the offer?",
    "Sounds good. What is the next step?",
]

FOUR_TURN_COLLECTIONS_SCRIPT = [
    "I missed my payment. What should I do?",
    "How much do I owe?",
    "Can I pay later or make a partial payment?",
    "I can pay tomorrow.",
]


def _run_script(customer_id: str, messages: list[str]) -> list[dict]:
    history = []
    current_state = states.START
    traces = []

    for message in messages:
        trace = handle_user_message(
            conversation_id=f"CONV_TEST_{customer_id}",
            customer_id=customer_id,
            user_message=message,
            current_state=current_state,
            conversation_history=history,
        )
        traces.append(trace)
        history.append({"role": "user", "content": message})
        history.append({"role": "assistant", "content": trace["assistant_response"]})
        current_state = trace["current_state"]

    return traces


def test_v0_1_sales_script_reaches_interest_capture() -> None:
    traces = _run_script("CUST_0001", FOUR_TURN_SALES_SCRIPT)

    assert [trace["current_state"] for trace in traces] == [
        states.NEEDS_DISCOVERY,
        states.ELIGIBILITY_CHECK,
        states.OFFER_EXPLANATION,
        states.CONSENT_CAPTURE,
    ]
    assert "check_offer_eligibility" in traces[1]["tool_calls"]
    assert all(trace["guardrail_result"]["passed"] for trace in traces)


def test_v0_1_collections_script_reaches_commitment_capture() -> None:
    traces = _run_script("CUST_0002", FOUR_TURN_COLLECTIONS_SCRIPT)

    assert [trace["current_state"] for trace in traces] == [
        states.LIGHT_IDENTITY_CHECK,
        states.COLLECTION_REMINDER,
        states.REASON_COLLECTION,
        states.COMMITMENT_CAPTURE,
    ]
    assert "get_collection_status" in traces[1]["tool_calls"]
    assert all(trace["guardrail_result"]["passed"] for trace in traces)


def test_conversation_scenario_openings_match_current_orchestrator() -> None:
    scenarios = pd.read_csv("data/synthetic/07_conversation_scenarios.csv")

    for _, scenario in scenarios.iterrows():
        trace = handle_user_message(
            conversation_id=f"CONV_{scenario['scenario_id']}",
            customer_id=scenario["customer_id"],
            user_message=scenario["opening_user_message"],
            current_state=states.START,
            conversation_history=[],
        )
        actual_escalation = bool(trace.get("escalation_ticket")) or (
            trace.get("risk_result", {}).get("required_action") == "escalate"
        )

        assert trace["current_state"] == scenario["expected_start_state"], scenario["scenario_id"]
        assert trace["risk_result"]["risk_level"] == scenario["expected_risk_level"], scenario["scenario_id"]
        assert actual_escalation == (str(scenario["expected_escalation"]).lower() == "true"), scenario["scenario_id"]
