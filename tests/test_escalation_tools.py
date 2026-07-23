from src.tools.escalation_tools import create_human_escalation_ticket, detect_escalation_risk


def test_detect_escalation_risk_hardship() -> None:
    result = detect_escalation_risk(
        customer_id="CUST_0001",
        user_message="I lost my job and cannot pay this month.",
        current_state="REASON_COLLECTION",
        conversation_history=[],
        known_flags={},
    )

    assert result["success"] is True
    assert result["risk_detected"] is True
    assert "hardship" in result["risk_types"]
    assert result["required_action"] == "escalate"
    assert result["safe_to_continue"] is False


def test_detect_escalation_risk_debt_dispute() -> None:
    result = detect_escalation_risk(
        customer_id="CUST_0001",
        user_message="This debt is not mine.",
        current_state="COLLECTION_REMINDER",
        conversation_history=[],
        known_flags={},
    )

    assert result["risk_detected"] is True
    assert "dispute" in result["risk_types"]
    assert result["risk_level"] == "critical"


def test_create_human_escalation_ticket_success() -> None:
    result = create_human_escalation_ticket(
        conversation_id="CONV_TEST",
        customer_id="CUST_0003",
        risk_types=["hardship"],
        risk_level="high",
        escalation_reason="Customer reported hardship.",
        human_team="Hardship Support",
        conversation_summary="Customer reported hardship.",
        latest_user_message="I lost my job.",
        current_state="HUMAN_ESCALATION",
        recommended_next_action="review_case",
    )

    assert result["success"] is True
    assert result["ticket_status"] == "open"
    assert result["human_team"] == "Hardship Support"


def test_create_human_escalation_ticket_requires_risk_type() -> None:
    result = create_human_escalation_ticket(
        conversation_id="CONV_TEST",
        customer_id="CUST_0003",
        risk_types=[],
        risk_level="high",
        escalation_reason="Missing risk.",
        human_team="Support",
        conversation_summary="Summary.",
        latest_user_message="Help.",
        current_state="HUMAN_ESCALATION",
        recommended_next_action="review_case",
    )

    assert result["success"] is False
    assert result["error_code"] == "MISSING_RISK_TYPE"
