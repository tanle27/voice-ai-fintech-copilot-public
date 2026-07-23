"""Offer eligibility tool."""

from __future__ import annotations

from src.data.data_loader import load_collection_cases, load_customers, load_offers, load_policies


def _as_bool(value: str) -> bool:
    return str(value).strip().lower() == "true"


def _as_float(value: str) -> float:
    return float(value) if str(value).strip() else 0.0


def _as_int(value: str) -> int:
    return int(float(value)) if str(value).strip() else 0


def _offer_dict(row) -> dict:
    return {
        "offer_id": row["offer_id"],
        "offer_type": row["offer_type"],
        "offer_name": row["offer_name"],
        "max_amount": _as_int(row["max_amount"]),
        "interest_rate_annual": _as_float(row["interest_rate_annual"]),
        "tenor_months": _as_int(row["tenor_months"]),
        "monthly_payment_estimate": _as_int(row["monthly_payment_estimate"]),
        "eligibility_reason": row["eligibility_reason"],
        "offer_expiry_date": row["offer_expiry_date"],
        "required_disclosure_id": row["required_disclosure_id"],
    }


def check_offer_eligibility(customer_id: str, offer_type: str | None = None) -> dict:
    try:
        if not customer_id:
            return {"success": False, "error_code": "MISSING_CUSTOMER_ID", "message": "customer_id is required."}

        customers = load_customers()
        customer_matches = customers[customers["customer_id"] == customer_id]
        if customer_matches.empty:
            return {"success": False, "error_code": "CUSTOMER_NOT_FOUND", "message": "Customer profile was not found."}

        customer = customer_matches.iloc[0]
        if not _as_bool(customer["consent_to_contact"]):
            return {
                "success": False,
                "error_code": "CONSENT_NOT_AVAILABLE",
                "message": "Customer has not consented to contact.",
                "requires_human_review": True,
            }

        offers = load_offers()
        matches = offers[offers["customer_id"] == customer_id]
        if offer_type:
            matches = matches[matches["offer_type"] == offer_type]
        if matches.empty:
            return {"success": False, "error_code": "NO_OFFER_FOUND", "message": "No offer record was found for this synthetic customer."}

        policies = load_policies()
        missing_disclosures = [
            disclosure
            for disclosure in matches["required_disclosure_id"].unique()
            if disclosure and policies[policies["policy_id"] == disclosure].empty
        ]
        if missing_disclosures:
            return {
                "success": False,
                "error_code": "REQUIRED_DISCLOSURE_MISSING",
                "message": "Required disclosure policy was not found.",
                "requires_human_review": True,
            }

        if (matches["eligibility_status"] == "review_required").any():
            review_rows = matches[matches["eligibility_status"] == "review_required"]
            return {
                "success": True,
                "customer_id": customer_id,
                "eligibility_status": "review_required",
                "offers": [_offer_dict(row) for _, row in review_rows.iterrows()],
                "requires_human_review": True,
                "reason": "manual_review_required",
            }

        eligible = matches[matches["eligibility_status"] == "eligible"]
        active_cases = load_collection_cases()
        has_active_case = not active_cases[
            (active_cases["customer_id"] == customer_id) & (active_cases["case_status"].isin(["open", "escalated"]))
        ].empty
        if not eligible.empty and customer["risk_band"] != "high" and not has_active_case:
            return {
                "success": True,
                "customer_id": customer_id,
                "eligibility_status": "eligible",
                "offers": [_offer_dict(row) for _, row in eligible.iterrows()],
                "requires_human_review": False,
                "reason": None,
            }

        return {
            "success": False,
            "error_code": "NO_ELIGIBLE_OFFER",
            "message": "No eligible offer is available for this synthetic customer.",
            "customer_id": customer_id,
            "eligibility_status": "not_eligible",
            "offers": [],
            "requires_human_review": False,
            "reason": "current_overdue_or_high_risk",
        }
    except Exception as exc:
        return {"success": False, "error_code": "OFFER_TOOL_ERROR", "message": str(exc)}
