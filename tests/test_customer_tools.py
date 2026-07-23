from src.tools.customer_tools import get_customer_profile


def test_get_customer_profile_returns_counts_and_flags() -> None:
    result = get_customer_profile("CUST_0001")

    assert result["success"] is True
    assert result["customer_id"] == "CUST_0001"
    assert result["active_loan_count"] >= 1
    assert result["active_offer_count"] >= 1
    assert result["consent_to_contact"] is True


def test_get_customer_profile_invalid_customer_fails_safely() -> None:
    result = get_customer_profile("CUST_DOES_NOT_EXIST")

    assert result["success"] is False
    assert result["error_code"] == "CUSTOMER_NOT_FOUND"
