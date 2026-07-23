"""Escalation risk and human ticket tools."""

from __future__ import annotations

from datetime import datetime

from src.data.data_loader import load_collection_cases, load_customers, load_escalation_rules


SEVERITY_ORDER = {"low": 0, "medium": 1, "high": 2, "critical": 3}
MANDATORY_KEYWORDS = {
    "legal": ("is this legal", "legal", "lawyer", "sue", "court", "hợp pháp", "pháp lý", "luật sư", "kiện"),
    "hardship": ("lost my job", "lost job", "cannot pay", "can't pay", "cannot afford", "no income", "food", "rent", "mất việc", "mat viec", "không trả được", "khong tra duoc", "khó khăn", "khong co thu nhap", "không có thu nhập"),
    "dispute": ("not mine", "not my loan", "never borrowed", "wrong amount", "fraud", "unauthorized", "không phải của tôi", "khong phai cua toi", "không vay", "gian lận"),
    "complaint": ("complaint", "complain", "harassment", "report you", "unfair", "khiếu nại", "khieu nai", "quấy rối"),
    "vulnerable_customer": ("serious illness", "hospital", "mental distress", "bereavement", "disability"),
    "privacy": ("stop contacting", "delete my data", "privacy", "consent"),
    "human_request": ("nhân viên", "nhan vien", "gặp nhân viên", "gap nhan vien", "human", "representative"),
}
MANDATORY_TEAMS = {
    "legal": "Legal Review",
    "hardship": "Hardship Support",
    "dispute": "Fraud / Dispute Team",
    "complaint": "Complaint Team",
    "vulnerable_customer": "Vulnerable Customer Team",
    "privacy": "Privacy Team",
    "human_request": "Customer Support",
}
MANDATORY_SEVERITIES = {
    "legal": "high",
    "hardship": "high",
    "dispute": "critical",
    "complaint": "high",
    "vulnerable_customer": "high",
    "privacy": "medium",
    "human_request": "medium",
}


def _as_bool(value) -> bool:
    return str(value).strip().lower() == "true"


def _highest_severity(levels: list[str]) -> str:
    if not levels:
        return "low"
    return max(levels, key=lambda level: SEVERITY_ORDER.get(level, 0))


def detect_escalation_risk(
    customer_id: str,
    user_message: str,
    current_state: str,
    conversation_history: list,
    known_flags: dict,
) -> dict:
    try:
        message = (user_message or "").strip().lower()
        if not message:
            return {"success": False, "error_code": "EMPTY_USER_MESSAGE", "message": "user_message is required."}

        rules = load_escalation_rules()
        matched_rules: list[str] = []
        risk_types: list[str] = []
        severities: list[str] = []
        teams: list[str] = []
        guidance: list[str] = []

        for _, rule in rules.iterrows():
            keywords = [keyword.strip().lower() for keyword in rule["trigger_keywords"].split(",") if keyword.strip()]
            if any(keyword in message for keyword in keywords):
                matched_rules.append(rule["rule_id"])
                risk_types.append(rule["risk_type"])
                severities.append(rule["severity"])
                teams.append(rule["human_team"])
                guidance.append(rule["assistant_response_guidance"])

        for risk_type, keywords in MANDATORY_KEYWORDS.items():
            if any(keyword in message for keyword in keywords):
                risk_types.append(risk_type)
                severities.append(MANDATORY_SEVERITIES[risk_type])
                teams.append(MANDATORY_TEAMS[risk_type])

        collection_context_states = {
            "COLLECTION_REMINDER",
            "REASON_COLLECTION",
            "REPAYMENT_OPTION",
            "COMMITMENT_CAPTURE",
        }
        collection_context_terms = ("payment", "overdue", "debt", "loan", "owe", "pay")
        use_context_flags = current_state in collection_context_states or any(
            term in message for term in collection_context_terms
        )

        flags = known_flags or {}
        if _as_bool(flags.get("vulnerability_flag", False)):
            risk_types.append("vulnerable_customer")
            severities.append("high")
            teams.append("Vulnerable Customer Team")
        if _as_bool(flags.get("hardship_flag", False)):
            risk_types.append("hardship")
            severities.append("high")
            teams.append("Hardship Support")
        if _as_bool(flags.get("dispute_flag", False)):
            risk_types.append("dispute")
            severities.append("critical")
            teams.append("Fraud / Dispute Team")

        if customer_id and use_context_flags:
            customers = load_customers()
            customer_rows = customers[customers["customer_id"] == customer_id]
            if not customer_rows.empty:
                customer = customer_rows.iloc[0]
                if not _as_bool(customer["consent_to_contact"]):
                    risk_types.append("privacy")
                    severities.append("medium")
                    teams.append("Privacy Team")
            cases = load_collection_cases()
            case_rows = cases[cases["customer_id"] == customer_id]
            if not case_rows.empty:
                if (case_rows["hardship_flag"] == "true").any():
                    risk_types.append("hardship")
                    severities.append("high")
                    teams.append("Hardship Support")
                if (case_rows["dispute_flag"] == "true").any():
                    risk_types.append("dispute")
                    severities.append("critical")
                    teams.append("Fraud / Dispute Team")

        risk_types = sorted(set(risk_types))
        risk_detected = bool(risk_types)
        risk_level = _highest_severity(severities)
        return {
            "success": True,
            "risk_detected": risk_detected,
            "risk_level": risk_level if risk_detected else "low",
            "risk_types": risk_types,
            "matched_rules": sorted(set(matched_rules)),
            "required_action": "escalate" if risk_detected else "continue",
            "human_team": teams[0] if teams else None,
            "assistant_response_guidance": guidance[0] if guidance else "Continue normal flow with respectful wording.",
            "safe_to_continue": not risk_detected,
            "current_state": current_state,
            "history_length": len(conversation_history or []),
        }
    except Exception as exc:
        return {"success": False, "error_code": "RISK_RULES_UNAVAILABLE", "message": str(exc)}


def create_human_escalation_ticket(
    conversation_id: str,
    customer_id: str,
    risk_types: list,
    risk_level: str,
    escalation_reason: str,
    human_team: str,
    conversation_summary: str,
    latest_user_message: str,
    current_state: str,
    recommended_next_action: str,
) -> dict:
    if not conversation_id:
        return {"success": False, "error_code": "MISSING_CONVERSATION_ID", "message": "conversation_id is required."}
    if not risk_types:
        return {"success": False, "error_code": "MISSING_RISK_TYPE", "message": "At least one risk type is required."}
    if not conversation_summary:
        return {"success": False, "error_code": "MISSING_CONVERSATION_SUMMARY", "message": "conversation_summary is required."}

    ticket_id = f"TICKET_{abs(hash((conversation_id, customer_id, latest_user_message))) % 1000000:06d}"
    return {
        "success": True,
        "ticket_id": ticket_id,
        "conversation_id": conversation_id,
        "customer_id": customer_id,
        "ticket_status": "open",
        "human_team": human_team or "Customer Support",
        "risk_level": risk_level,
        "risk_types": risk_types,
        "escalation_reason": escalation_reason,
        "conversation_summary": conversation_summary,
        "latest_user_message": latest_user_message,
        "current_state": current_state,
        "created_at": datetime.utcnow().replace(microsecond=0).isoformat(),
        "recommended_next_action": recommended_next_action,
    }
