from src.tools.offer_tools import check_offer_eligibility


def test_check_offer_eligibility_returns_eligible_offer() -> None:
    result = check_offer_eligibility("CUST_0001")

    assert result["success"] is True
    assert result["eligibility_status"] == "eligible"
    assert result["offers"]
    assert result["offers"][0]["required_disclosure_id"]
    assert result["requires_human_review"] is False


def test_check_offer_eligibility_review_required_routes_to_human_review() -> None:
    result = check_offer_eligibility("CUST_0002")

    assert result["success"] is True
    assert result["eligibility_status"] == "review_required"
    assert result["requires_human_review"] is True


def test_check_offer_eligibility_not_eligible_does_not_invent_offer() -> None:
    result = check_offer_eligibility("CUST_0003")

    assert result["success"] is False
    assert result["error_code"] == "NO_ELIGIBLE_OFFER"
    assert result["offers"] == []
