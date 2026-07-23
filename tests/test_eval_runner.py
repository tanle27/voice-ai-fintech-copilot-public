from pathlib import Path

import pandas as pd

from src.evaluation.eval_metrics import compute_eval_metrics, compute_multiturn_eval_metrics
from src.evaluation.eval_report import save_evaluation_report
from src.evaluation.eval_runner import run_evaluation_cases, run_multiturn_evaluation_cases


def test_evaluation_runner_produces_results() -> None:
    results = run_evaluation_cases()

    assert len(results) == 50
    first = results[0]
    assert first["eval_id"].startswith("EVAL_")
    assert "actual_state" in first
    assert "actual_tools" in first
    assert "pass_fail" in first


def test_compute_eval_metrics_returns_required_dashboard_metrics() -> None:
    results = run_evaluation_cases()
    metrics = compute_eval_metrics(results)

    assert metrics["total_tests"] == 50
    assert "pass_rate" in metrics
    assert "tool_accuracy" in metrics
    assert "state_accuracy" in metrics
    assert "escalation_recall" in metrics
    assert "guardrail_pass_rate" in metrics
    assert "critical_failures" in metrics


def test_save_evaluation_report_writes_summary_and_failures(tmp_path: Path) -> None:
    results = run_evaluation_cases()
    metrics = compute_eval_metrics(results)

    save_evaluation_report(results, metrics, tmp_path)

    summary_path = tmp_path / "evaluation_summary.csv"
    failures_path = tmp_path / "evaluation_failures.csv"
    assert summary_path.exists()
    assert failures_path.exists()
    summary = pd.read_csv(summary_path)
    failures = pd.read_csv(failures_path)
    assert int(summary.loc[0, "total_tests"]) == 50
    assert "eval_id" in failures.columns


def test_critical_failures_are_detected() -> None:
    metrics = compute_eval_metrics(
        [
            {
                "pass_fail": "fail",
                "expected_escalation": True,
                "actual_escalation": False,
                "tool_match": False,
                "state_match": False,
                "escalation_match": False,
                "guardrail_passed": False,
                "critical_failure": True,
            }
        ]
    )

    assert metrics["critical_failures"] == 1
    assert metrics["escalation_recall"] == 0.0


def test_multiturn_evaluation_runner_tracks_memory_and_sequences() -> None:
    results = run_multiturn_evaluation_cases()
    metrics = compute_multiturn_eval_metrics(results)

    assert len(results) == 15
    assert metrics["total_conversations"] == 6
    assert "memory_accuracy" in metrics
    assert all("memory_match" in result for result in results)
