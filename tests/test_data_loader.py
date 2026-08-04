from pathlib import Path

import pandas as pd
import pytest

from src.data.data_loader import (
    DATASET_SPECS,
    load_all_data,
    load_customers,
    load_dataset,
)
from src.data.generate_synthetic_data import generate_synthetic_data


EXPECTED_COUNTS = {
    "customers": 30,
    "loans": 30,
    "offers": 20,
    "payments": 100,
    "collection_cases": 20,
    "policies": 15,
    "conversation_scenarios": 20,
    "escalation_rules": 15,
    "next_best_actions": 20,
    "evaluation_cases": 50,
    "multiturn_evaluation_cases": 15,
    "llm_rag_evaluation_cases": 8,
    "agent_evaluation_cases": 8,
    "voice_evaluation_cases": 8,
    "streaming_conversation_cases": 15,
}


def test_generate_synthetic_data_creates_expected_files_and_counts(tmp_path: Path) -> None:
    row_counts = generate_synthetic_data(tmp_path)

    expected_files = {str(spec["filename"]) for spec in DATASET_SPECS.values()}
    assert set(row_counts) == expected_files
    assert row_counts["01_customers.csv"] == 30
    assert row_counts["02_loans.csv"] == 30
    assert row_counts["03_offers.csv"] == 20
    assert row_counts["04_payments.csv"] == 100
    assert row_counts["05_collection_cases.csv"] == 20
    assert row_counts["06_policies.csv"] == 15
    assert row_counts["07_conversation_scenarios.csv"] == 20
    assert row_counts["08_escalation_rules.csv"] == 15
    assert row_counts["09_next_best_actions.csv"] == 20
    assert row_counts["10_evaluation_cases.csv"] == 50
    assert row_counts["11_multiturn_evaluation_cases.csv"] == 15
    assert row_counts["12_llm_rag_evaluation_cases.csv"] == 8
    assert row_counts["13_agent_evaluation_cases.csv"] == 8
    assert row_counts["14_voice_evaluation_cases.csv"] == 8
    assert row_counts["14_streaming_conversation_cases.csv"] == 15

    for filename in expected_files:
        assert (tmp_path / filename).exists()


def test_load_all_data_validates_required_columns_and_duplicates(tmp_path: Path) -> None:
    generate_synthetic_data(tmp_path)

    loaded = load_all_data(tmp_path)

    assert set(loaded) == set(DATASET_SPECS)
    for dataset_name, df in loaded.items():
        spec = DATASET_SPECS[dataset_name]
        assert list(df.columns) == spec["columns"]
        assert len(df) == EXPECTED_COUNTS[dataset_name]
        assert not df[str(spec["id_column"])].duplicated().any()


def test_customer_data_includes_required_mvp_scenarios(tmp_path: Path) -> None:
    generate_synthetic_data(tmp_path)

    customers = load_customers(tmp_path)
    offers = load_dataset("offers", tmp_path)
    collection_cases = load_dataset("collection_cases", tmp_path)
    escalation_rules = load_dataset("escalation_rules", tmp_path)
    evaluation_cases = load_dataset("evaluation_cases", tmp_path)

    assert (offers["eligibility_status"] == "eligible").sum() >= 8
    assert (offers["eligibility_status"] == "not_eligible").sum() >= 5
    assert (offers["eligibility_status"] == "review_required").sum() >= 5
    assert (collection_cases["collection_stage"] == "early").any()
    assert (collection_cases["collection_stage"] == "mid").any()
    assert (collection_cases["collection_stage"] == "late").any()
    assert (collection_cases["hardship_flag"] == "true").any()
    assert (collection_cases["dispute_flag"] == "true").any()
    assert (customers["consent_to_contact"] == "false").any()
    assert {"legal", "hardship", "dispute", "complaint"}.issubset(
        set(escalation_rules["risk_type"])
    )
    assert (evaluation_cases["expected_escalation"] == "true").any()


def test_missing_file_returns_readable_error(tmp_path: Path) -> None:
    generate_synthetic_data(tmp_path)
    (tmp_path / "01_customers.csv").unlink()

    with pytest.raises(FileNotFoundError, match="Missing required data file for customers"):
        load_customers(tmp_path)


def test_missing_required_column_returns_readable_error(tmp_path: Path) -> None:
    generate_synthetic_data(tmp_path)
    customer_path = tmp_path / "01_customers.csv"
    df = pd.read_csv(customer_path, dtype=str)
    df = df.drop(columns=["full_name"])
    df.to_csv(customer_path, index=False)

    with pytest.raises(ValueError, match="customers is missing required columns: full_name"):
        load_customers(tmp_path)


def test_duplicate_ids_return_readable_error(tmp_path: Path) -> None:
    generate_synthetic_data(tmp_path)
    customer_path = tmp_path / "01_customers.csv"
    df = pd.read_csv(customer_path, dtype=str)
    df.loc[1, "customer_id"] = df.loc[0, "customer_id"]
    df.to_csv(customer_path, index=False)

    with pytest.raises(ValueError, match="customers contains duplicate IDs in customer_id"):
        load_customers(tmp_path)
