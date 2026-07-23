"""Evaluation report writer."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "data" / "outputs"


RESULT_COLUMNS = [
    "eval_id",
    "test_category",
    "customer_id",
    "input_message",
    "expected_intent",
    "actual_intent",
    "expected_state",
    "actual_state",
    "expected_tool",
    "actual_tools",
    "expected_escalation",
    "actual_escalation",
    "guardrail_passed",
    "pass_fail",
    "failure_reason",
    "critical_failure",
    "assistant_response",
]


def save_evaluation_report(
    results: list[dict],
    metrics: dict,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
) -> None:
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    summary_df = pd.DataFrame([metrics])
    summary_df.to_csv(output_path / "evaluation_summary.csv", index=False)

    failures = [result for result in results if result.get("pass_fail") == "fail"]
    failures_df = pd.DataFrame(failures, columns=RESULT_COLUMNS)
    failures_df.to_csv(output_path / "evaluation_failures.csv", index=False)
