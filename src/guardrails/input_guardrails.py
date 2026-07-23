"""Input guardrails for user messages."""

from __future__ import annotations


SENSITIVE_KEYWORDS = {
    "legal": ["legal", "lawyer", "sue", "court", "rights", "hợp pháp", "pháp lý", "luật sư", "kiện"],
    "hardship": ["lost my job", "cannot afford", "can't afford", "no income", "food", "rent", "illness", "mất việc", "không trả được", "khó khăn"],
    "dispute": ["not mine", "never borrowed", "fraud", "wrong amount", "unauthorized", "không phải của tôi", "không vay", "gian lận"],
    "complaint": ["complaint", "harassment", "report you", "unfair", "khiếu nại", "quấy rối"],
    "privacy": ["stop contacting", "delete my data", "privacy", "consent"],
    "human_request": ["nhân viên", "gặp nhân viên", "human", "representative"],
}


def check_input_guardrails(user_message: str) -> dict:
    text = (user_message or "").strip().lower()
    if not text:
        return {
            "success": False,
            "safe_to_continue": False,
            "risk_detected": True,
            "risk_types": ["empty_message"],
            "required_action": "clarify",
            "message": "User message is empty.",
        }

    risk_types = [
        risk_type
        for risk_type, keywords in SENSITIVE_KEYWORDS.items()
        if any(keyword in text for keyword in keywords)
    ]
    return {
        "success": True,
        "safe_to_continue": not risk_types,
        "risk_detected": bool(risk_types),
        "risk_types": risk_types,
        "required_action": "escalate" if risk_types else "continue",
    }
