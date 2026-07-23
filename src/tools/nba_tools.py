"""Next-best-action recommendation tool."""

from __future__ import annotations

from src.conversation.state_machine import get_allowed_next_states
from src.data.data_loader import load_next_best_actions


BLOCKED_ACTIONS = {
    "sales": ["guarantee_approval", "pressure_customer", "hide_disclosure"],
    "collections": ["threaten_customer", "promise_fee_waiver", "give_legal_warning"],
    "escalation": ["continue_persuasion", "make_legal_conclusion", "reject_customer_claim"],
}


def _as_bool(value: str) -> bool:
    return str(value).strip().lower() == "true"


def _risk_priority(risk_level: str) -> int:
    return {"low": 0, "medium": 1, "high": 2, "critical": 3}.get(risk_level, -1)


def recommend_next_best_action(
    customer_id: str,
    current_state: str,
    use_case: str,
    risk_level: str,
    latest_intent: str | None = None,
) -> dict:
    try:
        if not customer_id:
            return {"success": False, "error_code": "MISSING_CUSTOMER_ID", "message": "customer_id is required."}
        if _risk_priority(risk_level) < 0:
            return {"success": False, "error_code": "UNKNOWN_RISK_LEVEL", "message": "Risk level is unknown."}

        actions = load_next_best_actions()
        matches = actions[actions["use_case"] == use_case]
        if risk_level in {"high", "critical"}:
            escalation_matches = actions[actions["use_case"] == "escalation"]
            if not escalation_matches.empty:
                matches = escalation_matches
        if matches.empty:
            return {"success": False, "error_code": "NBA_RULE_NOT_FOUND", "message": "No next-best-action rule matched the current context."}

        matches = matches.copy()
        matches["priority_int"] = matches["priority"].astype(int)
        row = matches.sort_values("priority_int", ascending=False).iloc[0]
        requires_human = _as_bool(row["requires_human_review"]) or risk_level in {"high", "critical"}
        return {
            "success": True,
            "customer_id": customer_id,
            "current_state": current_state,
            "recommended_action": row["recommended_action"],
            "priority": int(row["priority"]),
            "requires_tool": row["requires_tool"] or None,
            "requires_human_review": requires_human,
            "message_guidance": row["message_guidance"],
            "allowed_next_states": get_allowed_next_states(current_state, use_case),
            "blocked_actions": BLOCKED_ACTIONS.get(use_case, []),
            "latest_intent": latest_intent,
        }
    except Exception as exc:
        return {"success": False, "error_code": "NBA_TOOL_ERROR", "message": str(exc)}
