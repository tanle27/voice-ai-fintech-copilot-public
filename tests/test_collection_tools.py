from src.tools.collection_tools import get_collection_status


def test_get_collection_status_returns_overdue_case() -> None:
    result = get_collection_status("CUST_0002")

    assert result["success"] is True
    assert result["loan_status"] == "overdue"
    assert result["dpd_days"] > 0
    assert result["overdue_amount"] > 0
    assert result["collection_stage"] == "early"


def test_get_collection_status_hardship_requires_human_review() -> None:
    result = get_collection_status("CUST_0003")

    assert result["success"] is True
    assert result["hardship_flag"] is True
    assert result["requires_human_review"] is True


def test_get_collection_status_no_case_fails_safely() -> None:
    result = get_collection_status("CUST_0001")

    assert result["success"] is False
    assert result["error_code"] == "COLLECTION_CASE_NOT_FOUND"
