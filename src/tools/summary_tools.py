"""Conversation summary tool."""

from __future__ import annotations


def create_call_summary(
    conversation_id: str,
    customer_id: str,
    messages: list,
    current_state: str,
    risk_flags: list,
    tool_outputs: list,
) -> dict:
    if not conversation_id:
        return {"success": False, "error_code": "MISSING_CONVERSATION_ID", "message": "conversation_id is required."}
    if not isinstance(messages, list):
        return {"success": False, "error_code": "INVALID_MESSAGES", "message": "messages must be a list."}

    user_messages = [
        str(message.get("content", "")).strip()
        for message in messages
        if isinstance(message, dict) and message.get("role") == "user" and message.get("content")
    ]
    key_points = user_messages[-3:] if user_messages else ["No customer message was provided."]
    risk_flags = list(risk_flags or [])
    use_case = "escalation" if risk_flags or current_state == "HUMAN_ESCALATION" else "mixed"
    outcome = "escalated_to_human_review" if use_case == "escalation" else "conversation_summarized"
    summary = " ".join(key_points)
    if risk_flags:
        summary = f"Customer messages: {summary} Risk flags detected: {', '.join(risk_flags)}."

    return {
        "success": True,
        "conversation_id": conversation_id,
        "customer_id": customer_id,
        "summary": summary,
        "use_case": use_case,
        "customer_intent": "risk_or_support_request" if risk_flags else "general_request",
        "key_points": key_points,
        "outcome": outcome,
        "risk_flags": risk_flags,
        "next_action": "Human specialist should review the case." if risk_flags else "Continue according to the state machine.",
        "requires_human_review": bool(risk_flags),
        "tool_output_count": len(tool_outputs or []),
    }
