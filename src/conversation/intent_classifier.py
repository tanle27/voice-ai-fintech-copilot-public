"""Rule-based intent classification for the MVP."""

from __future__ import annotations

from src.conversation import states


KEYWORD_RULES: list[tuple[str, str, float, tuple[str, ...]]] = [
    ("legal_advice_request", "escalation", 0.95, ("legal", "law", "lawyer", "sue", "court", "rights", "hợp pháp", "pháp lý", "luật sư", "kiện")),
    ("debt_dispute", "escalation", 0.95, ("not mine", "never borrowed", "wrong amount", "fraud", "unauthorized", "identity theft", "used my name", "used my identity", "không phải của tôi", "khong phai cua toi", "không vay", "khong vay", "gian lận", "không đúng")),
    ("complaint", "escalation", 0.95, ("complaint", "complain", "harassment", "report you", "unfair", "khiếu nại", "khieu nai", "quấy rối", "bao cao")),
    ("hardship_claim", "escalation", 0.95, ("lost my job", "lost job", "no income", "cannot afford", "can't afford", "cannot pay", "can't pay", "food", "rent", "illness", "hospital", "mất việc", "mat viec", "không trả được", "khong tra duoc", "không có thu nhập", "khó khăn", "tiền ăn", "tiền nhà")),
    ("privacy_request", "escalation", 0.9, ("stop contacting", "stop contact", "do not call", "delete my data", "privacy", "consent")),
    ("human_request", "escalation", 0.9, ("human", "person", "agent", "manager", "representative", "nhân viên", "nhan vien", "gặp người", "gap nguoi")),
    ("real_data_question", "escalation", 0.9, ("real account", "real data", "actual bank", "my real", "production")),
    ("summary_request", "unknown", 0.85, ("summarize", "summary", "recap", "tóm tắt", "tom tat")),
    ("payment_commitment", "collections", 0.85, ("pay tomorrow", "pay next", "will pay", "can pay", "promise", "pay on", "trả vào ngày mai", "tra vao ngay mai", "ngày mai", "toi co the tra", "tôi có thể trả")),
    ("repayment_option_query", "collections", 0.85, ("pay later", "partial payment", "repayment", "extension", "waive", "option", "cannot pay today", "can't pay today", "trả sau", "tra sau", "trả một phần", "gia hạn", "miễn", "lựa chọn")),
    ("collection_status_query", "collections", 0.85, ("overdue", "how much", "owe", "balance", "due", "payment status", "full amount", "trễ hạn", "tre han", "quá hạn", "qua han", "bao nhiêu ngày", "bao nhieu ngay", "nợ bao nhiêu", "no bao nhieu")),
    ("missed_payment", "collections", 0.85, ("missed", "forgot", "forgot to pay", "late payment", "did i miss", "trễ thanh toán", "tre thanh toan", "quên trả", "quen tra", "quên thanh toán", "quen thanh toan")),
    ("decline_offer", "sales", 0.8, ("not interested", "decline", "no thanks", "don't want")),
    ("sales_objection", "sales", 0.8, ("too high", "not sure", "need more time", "expensive", "rate")),
    ("customer_interest", "sales", 0.8, ("interested", "continue", "sounds good", "proceed", "next step", "tôi quan tâm", "toi quan tam", "nghe ổn", "nghe on")),
    ("disclosure_question", "sales", 0.85, ("disclosure", "fine print", "fees", "condition")),
    ("offer_terms_query", "sales", 0.85, ("terms", "interest", "tenor", "monthly", "borrow", "amount", "guarantee", "approval", "lãi suất", "lai suat", "kỳ hạn", "ky han", "hàng tháng", "thêm về", "them ve")),
    ("offer_follow_up", "sales", 0.8, ("tell me more", "explain", "details", "more about")),
    ("sales_offer_inquiry", "sales", 0.85, ("offer", "loan", "credit card", "eligible", "qualify", "product", "khoản vay", "khoan vay", "vay nào", "vay nao", "ưu đãi", "uu dai")),
]


def classify_intent(user_message: str) -> dict:
    text = (user_message or "").strip().lower()
    if not text:
        return _result("unknown", "unknown", 0.0, [])

    for intent, use_case, confidence, keywords in KEYWORD_RULES:
        matched = [keyword for keyword in keywords if keyword in text]
        if matched:
            return _result(intent, use_case, confidence, matched)

    return _result("unknown", "unknown", 0.25, [], needs_clarification=True)


def classify_intent_with_context(user_message: str, current_state: str, memory: dict | None) -> dict:
    result = classify_intent(user_message)
    if result["intent"] != "unknown":
        return _apply_context_use_case(result, current_state, memory)

    text = (user_message or "").strip().lower()
    memory = memory or {}

    if current_state in {states.ELIGIBILITY_CHECK, states.OFFER_EXPLANATION} and any(
        phrase in text for phrase in ("tell me more", "explain", "details", "more")
    ):
        return _result("offer_follow_up", "sales", 0.76, ["context_follow_up"])

    if current_state in {states.ELIGIBILITY_CHECK, states.OFFER_EXPLANATION, states.OBJECTION_HANDLING} and any(
        phrase in text for phrase in ("yes", "ok", "okay", "sure")
    ):
        return _result("customer_interest", "sales", 0.72, ["context_affirmation"])

    if current_state in {states.COLLECTION_REMINDER, states.REASON_COLLECTION} and any(
        phrase in text for phrase in ("i forgot", "forgot", "missed it", "late")
    ):
        return _result("missed_payment", "collections", 0.74, ["context_collection_reason"])

    if current_state in {states.REPAYMENT_OPTION, states.REASON_COLLECTION} and any(
        phrase in text for phrase in ("tomorrow", "next week", "friday", "monday", "pay then")
    ):
        return _result("payment_commitment", "collections", 0.78, ["context_payment_date"])

    if memory.get("latest_collection_status") and any(phrase in text for phrase in ("amount", "full", "today")):
        return _result("collection_status_query", "collections", 0.7, ["memory_collection_status"])

    if memory.get("selected_offer") and any(phrase in text for phrase in ("interest", "monthly", "tenor", "terms")):
        return _result("offer_terms_query", "sales", 0.78, ["memory_selected_offer"])

    return _apply_context_use_case(result, current_state, memory)


def _apply_context_use_case(result: dict, current_state: str, memory: dict | None) -> dict:
    if result.get("use_case") != "unknown":
        return result
    remembered_use_case = (memory or {}).get("use_case")
    if remembered_use_case in {"sales", "collections"}:
        result["use_case"] = remembered_use_case
    elif current_state == states.START:
        return result
    elif current_state in states.COLLECTIONS_STATES:
        result["use_case"] = "collections"
    elif current_state in states.SALES_STATES:
        result["use_case"] = "sales"
    return result


def _result(
    intent: str,
    use_case: str,
    confidence: float,
    matched_keywords: list[str],
    needs_clarification: bool = False,
) -> dict:
    return {
        "intent": intent,
        "use_case": use_case,
        "confidence": confidence,
        "matched_keywords": matched_keywords,
        "needs_clarification": needs_clarification,
    }
