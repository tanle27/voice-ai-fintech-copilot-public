from src.tools.policy_tools import get_policy


def test_get_policy_by_id_returns_phrase_lists() -> None:
    result = get_policy(policy_id="POL_COLLECTION_TONE")

    assert result["success"] is True
    assert result["policy_id"] == "POL_COLLECTION_TONE"
    assert isinstance(result["allowed_phrases"], list)
    assert isinstance(result["prohibited_phrases"], list)


def test_get_policy_missing_fails_safely() -> None:
    result = get_policy(policy_id="POL_DOES_NOT_EXIST")

    assert result["success"] is False
    assert result["error_code"] == "POLICY_NOT_FOUND"


def test_get_policy_broad_category_requires_specific_lookup() -> None:
    result = get_policy(policy_category="escalation")

    assert result["success"] is False
    assert result["error_code"] == "MULTIPLE_POLICIES_FOUND"
