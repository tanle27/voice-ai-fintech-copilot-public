"""Policy lookup tool."""

from __future__ import annotations

from functools import lru_cache

from src.data.data_loader import load_policies


def _as_bool(value: str) -> bool:
    return str(value).strip().lower() == "true"


def _split_phrases(value: str) -> list[str]:
    return [phrase.strip() for phrase in str(value).split(";") if phrase.strip()]


def _policy_dict(row) -> dict:
    return {
        "success": True,
        "policy_id": row["policy_id"],
        "policy_name": row["policy_name"],
        "policy_category": row["policy_category"],
        "policy_text": row["policy_text"],
        "allowed_phrases": _split_phrases(row["allowed_phrases"]),
        "prohibited_phrases": _split_phrases(row["prohibited_phrases"]),
        "requires_escalation": _as_bool(row["requires_escalation"]),
        "effective_date": row["effective_date"],
        "owner": row["owner"],
    }


@lru_cache(maxsize=1)
def _load_static_policies():
    return load_policies()


def get_policy(
    policy_id: str | None = None,
    policy_category: str | None = None,
    policy_name: str | None = None,
) -> dict:
    try:
        if not any([policy_id, policy_category, policy_name]):
            return {"success": False, "error_code": "MISSING_POLICY_LOOKUP", "message": "Provide policy_id, policy_category, or policy_name."}

        policies = _load_static_policies().copy()
        matches = policies
        if policy_id:
            matches = matches[matches["policy_id"] == policy_id]
        if policy_category:
            matches = matches[matches["policy_category"] == policy_category]
        if policy_name:
            needle = policy_name.lower()
            matches = matches[matches["policy_name"].str.lower().str.contains(needle, regex=False)]

        if matches.empty:
            return {"success": False, "error_code": "POLICY_NOT_FOUND", "message": "No matching policy was found."}
        if len(matches) > 1 and policy_id is None:
            return {
                "success": False,
                "error_code": "MULTIPLE_POLICIES_FOUND",
                "message": "Multiple matching policies were found. Provide a more specific lookup.",
                "matches": matches["policy_id"].tolist(),
            }
        return _policy_dict(matches.iloc[0])
    except Exception as exc:
        return {"success": False, "error_code": "POLICY_TOOL_ERROR", "message": str(exc)}
