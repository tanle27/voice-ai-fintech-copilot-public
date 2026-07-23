"""Collection status tool."""

from __future__ import annotations

from src.data.data_loader import load_collection_cases, load_customers, load_loans


def _as_bool(value: str) -> bool:
    return str(value).strip().lower() == "true"


def _as_int(value: str) -> int:
    return int(float(value)) if str(value).strip() else 0


def get_collection_status(customer_id: str, loan_id: str | None = None) -> dict:
    try:
        if not customer_id:
            return {"success": False, "error_code": "MISSING_CUSTOMER_ID", "message": "customer_id is required."}

        customers = load_customers()
        if customers[customers["customer_id"] == customer_id].empty:
            return {"success": False, "error_code": "CUSTOMER_NOT_FOUND", "message": "Customer profile was not found."}

        loans = load_loans()
        loan_matches = loans[loans["customer_id"] == customer_id]
        if loan_id:
            loan_matches = loan_matches[loan_matches["loan_id"] == loan_id]
        if loan_matches.empty:
            return {"success": False, "error_code": "LOAN_NOT_FOUND", "message": "Loan was not found for this synthetic customer."}

        overdue_loans = loan_matches[loan_matches["loan_status"] == "overdue"]
        loan = overdue_loans.iloc[0] if not overdue_loans.empty else loan_matches.iloc[0]

        cases = load_collection_cases()
        case_matches = cases[(cases["customer_id"] == customer_id) & (cases["loan_id"] == loan["loan_id"])]
        case = case_matches.iloc[0] if not case_matches.empty else None

        if loan["loan_status"] != "overdue":
            return {
                "success": False,
                "error_code": "COLLECTION_CASE_NOT_FOUND",
                "message": "No active collection case was found for this synthetic customer.",
                "customer_id": customer_id,
                "loan_id": loan["loan_id"],
                "loan_status": loan["loan_status"],
                "requires_human_review": False,
            }

        hardship_flag = _as_bool(case["hardship_flag"]) if case is not None else False
        dispute_flag = _as_bool(case["dispute_flag"]) if case is not None else False
        case_status = case["case_status"] if case is not None else None
        return {
            "success": True,
            "customer_id": customer_id,
            "loan_id": loan["loan_id"],
            "loan_status": loan["loan_status"],
            "dpd_days": _as_int(loan["dpd_days"]),
            "overdue_amount": _as_int(case["overdue_amount"]) if case is not None else _as_int(loan["monthly_installment"]),
            "outstanding_balance": _as_int(loan["outstanding_balance"]),
            "monthly_installment": _as_int(loan["monthly_installment"]),
            "next_due_date": loan["next_due_date"],
            "collection_stage": loan["collection_stage"],
            "last_contact_date": case["last_contact_date"] if case is not None and case["last_contact_date"] else None,
            "contact_attempts_7d": _as_int(case["contact_attempts_7d"]) if case is not None else 0,
            "promise_to_pay_date": case["promise_to_pay_date"] if case is not None and case["promise_to_pay_date"] else None,
            "hardship_flag": hardship_flag,
            "dispute_flag": dispute_flag,
            "recommended_tone": case["recommended_tone"] if case is not None else "neutral",
            "case_status": case_status,
            "requires_human_review": hardship_flag or dispute_flag or case_status == "escalated",
        }
    except Exception as exc:
        return {"success": False, "error_code": "COLLECTION_TOOL_ERROR", "message": str(exc)}
