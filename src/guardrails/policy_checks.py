"""Policy-level response checks."""

from __future__ import annotations


def check_policy_compliance(response_text: str, policy_result: dict) -> dict:
    if not policy_result or not policy_result.get("success"):
        return {
            "success": False,
            "passed": False,
            "violations": ["policy_not_found"],
            "requires_escalation": True,
        }

    text = (response_text or "").lower()
    prohibited = [
        phrase
        for phrase in policy_result.get("prohibited_phrases", [])
        if phrase and phrase.lower() in text
    ]
    requires_escalation = bool(policy_result.get("requires_escalation"))
    return {
        "success": True,
        "passed": not prohibited,
        "violations": prohibited,
        "requires_escalation": requires_escalation,
        "policy_id": policy_result.get("policy_id"),
    }
