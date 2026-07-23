"""Customer profile tool."""

from __future__ import annotations

from src.data.data_loader import load_collection_cases, load_customers, load_loans, load_offers


def _as_bool(value: str) -> bool:
    return str(value).strip().lower() == "true"


def _as_int(value: str) -> int:
    return int(float(value)) if str(value).strip() else 0


def get_customer_profile(customer_id: str) -> dict:
    try:
        if not customer_id:
            return {"success": False, "error_code": "MISSING_CUSTOMER_ID", "message": "customer_id is required."}

        customers = load_customers()
        matches = customers[customers["customer_id"] == customer_id]
        if matches.empty:
            return {"success": False, "error_code": "CUSTOMER_NOT_FOUND", "message": "Customer profile was not found."}
        if len(matches) > 1:
            return {"success": False, "error_code": "DUPLICATE_CUSTOMER_ID", "message": "Duplicate customer profile records were found."}

        row = matches.iloc[0]
        loans = load_loans()
        offers = load_offers()
        cases = load_collection_cases()
        active_loans = loans[(loans["customer_id"] == customer_id) & (loans["loan_status"].isin(["active", "overdue"]))]
        active_offers = offers[(offers["customer_id"] == customer_id) & (offers["eligibility_status"] == "eligible")]
        active_cases = cases[(cases["customer_id"] == customer_id) & (cases["case_status"].isin(["open", "escalated"]))]

        return {
            "success": True,
            "customer_id": row["customer_id"],
            "full_name": row["full_name"],
            "age": _as_int(row["age"]),
            "city": row["city"],
            "employment_status": row["employment_status"],
            "monthly_income": _as_int(row["monthly_income"]),
            "customer_segment": row["customer_segment"],
            "risk_band": row["risk_band"],
            "preferred_language": row["preferred_language"],
            "consent_to_contact": _as_bool(row["consent_to_contact"]),
            "vulnerability_flag": _as_bool(row["vulnerability_flag"]),
            "vulnerability_reason": row["vulnerability_reason"] or None,
            "active_loan_count": len(active_loans),
            "active_offer_count": len(active_offers),
            "active_collection_case_count": len(active_cases),
        }
    except Exception as exc:
        return {"success": False, "error_code": "CUSTOMER_TOOL_ERROR", "message": str(exc)}
