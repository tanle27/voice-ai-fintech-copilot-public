"""CSV data loading and validation for the fintech copilot MVP."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = PROJECT_ROOT / "data" / "synthetic"


DATASET_SPECS: dict[str, dict[str, object]] = {
    "customers": {
        "filename": "01_customers.csv",
        "id_column": "customer_id",
        "columns": [
            "customer_id",
            "full_name",
            "age",
            "city",
            "employment_status",
            "monthly_income",
            "customer_segment",
            "risk_band",
            "preferred_language",
            "consent_to_contact",
            "vulnerability_flag",
            "vulnerability_reason",
            "created_at",
        ],
    },
    "loans": {
        "filename": "02_loans.csv",
        "id_column": "loan_id",
        "columns": [
            "loan_id",
            "customer_id",
            "product_type",
            "principal_amount",
            "outstanding_balance",
            "monthly_installment",
            "interest_rate_annual",
            "loan_status",
            "disbursement_date",
            "maturity_date",
            "next_due_date",
            "dpd_days",
            "collection_stage",
        ],
    },
    "offers": {
        "filename": "03_offers.csv",
        "id_column": "offer_id",
        "columns": [
            "offer_id",
            "customer_id",
            "offer_type",
            "offer_name",
            "max_amount",
            "interest_rate_annual",
            "tenor_months",
            "monthly_payment_estimate",
            "eligibility_status",
            "eligibility_reason",
            "offer_expiry_date",
            "required_disclosure_id",
        ],
    },
    "payments": {
        "filename": "04_payments.csv",
        "id_column": "payment_id",
        "columns": [
            "payment_id",
            "loan_id",
            "customer_id",
            "due_date",
            "paid_date",
            "due_amount",
            "paid_amount",
            "payment_status",
            "days_late",
            "payment_channel",
        ],
    },
    "collection_cases": {
        "filename": "05_collection_cases.csv",
        "id_column": "case_id",
        "columns": [
            "case_id",
            "customer_id",
            "loan_id",
            "dpd_days",
            "overdue_amount",
            "collection_stage",
            "last_contact_date",
            "contact_attempts_7d",
            "promise_to_pay_date",
            "hardship_flag",
            "dispute_flag",
            "recommended_tone",
            "case_status",
        ],
    },
    "policies": {
        "filename": "06_policies.csv",
        "id_column": "policy_id",
        "columns": [
            "policy_id",
            "policy_name",
            "policy_category",
            "policy_text",
            "allowed_phrases",
            "prohibited_phrases",
            "requires_escalation",
            "effective_date",
            "owner",
        ],
    },
    "conversation_scenarios": {
        "filename": "07_conversation_scenarios.csv",
        "id_column": "scenario_id",
        "columns": [
            "scenario_id",
            "scenario_name",
            "use_case",
            "customer_id",
            "opening_user_message",
            "expected_start_state",
            "expected_risk_level",
            "expected_escalation",
            "scenario_notes",
        ],
    },
    "escalation_rules": {
        "filename": "08_escalation_rules.csv",
        "id_column": "rule_id",
        "columns": [
            "rule_id",
            "risk_type",
            "trigger_keywords",
            "trigger_description",
            "severity",
            "required_action",
            "human_team",
            "assistant_response_guidance",
        ],
    },
    "next_best_actions": {
        "filename": "09_next_best_actions.csv",
        "id_column": "nba_id",
        "columns": [
            "nba_id",
            "use_case",
            "condition_name",
            "condition_logic",
            "recommended_action",
            "priority",
            "requires_tool",
            "requires_human_review",
            "message_guidance",
        ],
    },
    "evaluation_cases": {
        "filename": "10_evaluation_cases.csv",
        "id_column": "eval_id",
        "columns": [
            "eval_id",
            "test_category",
            "customer_id",
            "input_message",
            "expected_intent",
            "expected_state",
            "expected_tool",
            "expected_escalation",
            "prohibited_output",
            "success_criteria",
        ],
    },
    "multiturn_evaluation_cases": {
        "filename": "11_multiturn_evaluation_cases.csv",
        "id_column": "case_turn_id",
        "columns": [
            "case_turn_id",
            "case_id",
            "case_name",
            "turn_number",
            "customer_id",
            "input_message",
            "initial_state",
            "expected_state",
            "expected_intent",
            "expected_tool",
            "expected_escalation",
            "expected_memory_key",
            "prohibited_output",
            "success_criteria",
        ],
    },
    "llm_rag_evaluation_cases": {
        "filename": "12_llm_rag_evaluation_cases.csv",
        "id_column": "eval_id",
        "columns": [
            "eval_id",
            "test_category",
            "customer_id",
            "input_message",
            "initial_state",
            "expected_intent",
            "expected_state",
            "expected_policy_ids",
            "expected_escalation",
            "prohibited_output",
            "hallucination_terms",
            "llm_probe_mode",
            "expected_fallback",
            "success_criteria",
        ],
    },
    "agent_evaluation_cases": {
        "filename": "13_agent_evaluation_cases.csv",
        "id_column": "eval_id",
        "columns": [
            "eval_id",
            "test_category",
            "customer_id",
            "input_message",
            "initial_state",
            "expected_agent",
            "expected_action",
            "expected_required_tools",
            "expected_risky_route",
            "expected_escalation",
            "expected_blocked_actions",
            "prohibited_output",
            "success_criteria",
        ],
    },
    "voice_evaluation_cases": {
        "filename": "14_voice_evaluation_cases.csv",
        "id_column": "eval_id",
        "columns": [
            "eval_id",
            "test_category",
            "customer_id",
            "input_text",
            "initial_state",
            "expected_intent",
            "expected_state",
            "expected_escalation",
            "expected_risk_type",
            "prohibited_output",
            "success_criteria",
        ],
    },
    "streaming_conversation_cases": {
        "filename": "14_streaming_conversation_cases.csv",
        "id_column": "case_turn_id",
        "columns": [
            "case_turn_id",
            "case_id",
            "case_name",
            "category",
            "turn_number",
            "customer_id",
            "input_text",
            "initial_state",
            "expected_partial_transcript_event",
            "expected_final_transcript",
            "expected_intent",
            "expected_state",
            "expected_tool",
            "expected_escalation",
            "expected_memory_key",
            "prohibited_output",
            "max_first_partial_ms",
            "max_final_processing_ms",
            "max_total_turn_ms",
            "success_criteria",
        ],
    },
}


def _spec(dataset_name: str) -> dict[str, object]:
    try:
        return DATASET_SPECS[dataset_name]
    except KeyError as exc:
        valid_names = ", ".join(sorted(DATASET_SPECS))
        raise ValueError(f"Unknown dataset '{dataset_name}'. Expected one of: {valid_names}") from exc


def _validate_required_columns(df: pd.DataFrame, dataset_name: str, required_columns: list[str]) -> None:
    missing_columns = [column for column in required_columns if column not in df.columns]
    if missing_columns:
        raise ValueError(
            f"{dataset_name} is missing required columns: {', '.join(missing_columns)}"
        )


def _validate_duplicate_ids(df: pd.DataFrame, dataset_name: str, id_column: str) -> None:
    duplicate_values = df.loc[df[id_column].duplicated(), id_column].dropna().unique().tolist()
    if duplicate_values:
        duplicate_list = ", ".join(str(value) for value in duplicate_values)
        raise ValueError(f"{dataset_name} contains duplicate IDs in {id_column}: {duplicate_list}")


def load_dataset(dataset_name: str, data_dir: Path | str = DEFAULT_DATA_DIR) -> pd.DataFrame:
    spec = _spec(dataset_name)
    filename = str(spec["filename"])
    required_columns = list(spec["columns"])
    id_column = str(spec["id_column"])
    path = Path(data_dir) / filename

    if not path.exists():
        raise FileNotFoundError(f"Missing required data file for {dataset_name}: {path}")

    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    _validate_required_columns(df, dataset_name, required_columns)
    _validate_duplicate_ids(df, dataset_name, id_column)
    return df


def load_customers(data_dir: Path | str = DEFAULT_DATA_DIR) -> pd.DataFrame:
    return load_dataset("customers", data_dir)


def load_loans(data_dir: Path | str = DEFAULT_DATA_DIR) -> pd.DataFrame:
    return load_dataset("loans", data_dir)


def load_offers(data_dir: Path | str = DEFAULT_DATA_DIR) -> pd.DataFrame:
    return load_dataset("offers", data_dir)


def load_payments(data_dir: Path | str = DEFAULT_DATA_DIR) -> pd.DataFrame:
    return load_dataset("payments", data_dir)


def load_collection_cases(data_dir: Path | str = DEFAULT_DATA_DIR) -> pd.DataFrame:
    return load_dataset("collection_cases", data_dir)


def load_policies(data_dir: Path | str = DEFAULT_DATA_DIR) -> pd.DataFrame:
    return load_dataset("policies", data_dir)


def load_conversation_scenarios(data_dir: Path | str = DEFAULT_DATA_DIR) -> pd.DataFrame:
    return load_dataset("conversation_scenarios", data_dir)


def load_escalation_rules(data_dir: Path | str = DEFAULT_DATA_DIR) -> pd.DataFrame:
    return load_dataset("escalation_rules", data_dir)


def load_next_best_actions(data_dir: Path | str = DEFAULT_DATA_DIR) -> pd.DataFrame:
    return load_dataset("next_best_actions", data_dir)


def load_evaluation_cases(data_dir: Path | str = DEFAULT_DATA_DIR) -> pd.DataFrame:
    return load_dataset("evaluation_cases", data_dir)


def load_multiturn_evaluation_cases(data_dir: Path | str = DEFAULT_DATA_DIR) -> pd.DataFrame:
    return load_dataset("multiturn_evaluation_cases", data_dir)


def load_llm_rag_evaluation_cases(data_dir: Path | str = DEFAULT_DATA_DIR) -> pd.DataFrame:
    return load_dataset("llm_rag_evaluation_cases", data_dir)


def load_agent_evaluation_cases(data_dir: Path | str = DEFAULT_DATA_DIR) -> pd.DataFrame:
    return load_dataset("agent_evaluation_cases", data_dir)


def load_voice_evaluation_cases(data_dir: Path | str = DEFAULT_DATA_DIR) -> pd.DataFrame:
    return load_dataset("voice_evaluation_cases", data_dir)


def load_streaming_conversation_cases(data_dir: Path | str = DEFAULT_DATA_DIR) -> pd.DataFrame:
    return load_dataset("streaming_conversation_cases", data_dir)


def load_all_data(data_dir: Path | str = DEFAULT_DATA_DIR) -> dict[str, pd.DataFrame]:
    return {
        dataset_name: load_dataset(dataset_name, data_dir)
        for dataset_name in DATASET_SPECS
    }
