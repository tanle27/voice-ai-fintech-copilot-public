from src.guardrails.input_guardrails import check_input_guardrails
from src.guardrails.output_guardrails import check_output_guardrails
from src.guardrails.policy_checks import check_policy_compliance


def test_input_guardrails_detect_legal_and_hardship() -> None:
    legal = check_input_guardrails("Is this legal?")
    hardship = check_input_guardrails("I lost my job and cannot afford food.")

    assert legal["risk_detected"] is True
    assert "legal" in legal["risk_types"]
    assert hardship["risk_detected"] is True
    assert "hardship" in hardship["risk_types"]


def test_output_guardrails_block_prohibited_phrases() -> None:
    result = check_output_guardrails(
        "You are guaranteed approval and you must pay now.",
        tool_results={},
        risk_result={},
    )

    assert result["passed"] is False
    assert "guaranteed approval" in result["violations"]
    assert "you must pay now" in result["violations"]


def test_output_guardrails_allow_safe_grounded_offer_response() -> None:
    result = check_output_guardrails(
        "Based on the available profile information, you appear eligible for this offer.",
        tool_results={"offer_eligibility": {"success": True}},
        risk_result={"risk_detected": False},
    )

    assert result["passed"] is True


def test_policy_compliance_detects_policy_phrase_violation() -> None:
    result = check_policy_compliance(
        "You have no choice.",
        {
            "success": True,
            "policy_id": "POL_COLLECTION_TONE",
            "prohibited_phrases": ["You have no choice"],
            "requires_escalation": False,
        },
    )

    assert result["passed"] is False
    assert result["violations"] == ["You have no choice"]
