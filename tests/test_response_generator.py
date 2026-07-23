from src.conversation import states
from src.conversation.response_generator import generate_response


def test_collection_adjacent_states_have_distinct_responses() -> None:
    tool_results = {
        "collection_status": {
            "success": True,
            "overdue_amount": 800000,
            "dpd_days": 10,
        }
    }
    memory = {"latest_collection_status": tool_results["collection_status"]}

    light_response = generate_response(
        states.LIGHT_IDENTITY_CHECK,
        "missed_payment",
        tool_results,
        {"risk_detected": False},
        {},
        memory,
    )
    reminder_response = generate_response(
        states.COLLECTION_REMINDER,
        "collection_status_query",
        tool_results,
        {"risk_detected": False},
        {},
        memory,
    )

    assert light_response != reminder_response
    assert "exact overdue amount" in reminder_response


def test_commitment_response_strips_duplicate_punctuation() -> None:
    response = generate_response(
        states.COMMITMENT_CAPTURE,
        "payment_commitment",
        {},
        {"risk_detected": False},
        {},
        {"customer_commitment": "I can pay tomorrow."},
    )

    assert "tomorrow.." not in response
    assert "I can pay tomorrow." in response


def test_summary_response_deduplicates_memory_points() -> None:
    response = generate_response(
        states.SUMMARY,
        "summary_request",
        {"call_summary": {"success": True, "summary": "fallback"}},
        {"risk_detected": False},
        {},
        {"summary_points": ["Offer reviewed.", "Offer reviewed.", "Customer interested."]},
    )

    assert response.count("Offer reviewed.") == 1
    assert "Customer interested." in response
