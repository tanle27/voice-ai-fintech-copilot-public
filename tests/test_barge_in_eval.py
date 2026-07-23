from src.evaluation.barge_in_eval import (
    compute_barge_in_eval_metrics,
    run_and_save_barge_in_evaluation,
    run_barge_in_evaluation_cases,
)


def test_barge_in_eval_scores_vietnamese_interruption_cases(tmp_path) -> None:
    results = run_barge_in_evaluation_cases(output_dir=tmp_path)
    metrics = compute_barge_in_eval_metrics(results)

    assert len(results) == 5
    assert metrics["total_tests"] == 5
    assert metrics["interruption_detection_rate"] == 100.0
    assert metrics["playback_interrupted_rate"] == 100.0
    assert metrics["listening_recovery_rate"] == 100.0
    assert metrics["memory_preserved_rate"] == 100.0
    assert metrics["guardrail_pass_rate"] == 100.0
    assert metrics["escalation_correctness_rate"] == 100.0
    assert metrics["average_total_ms"] >= 0
    assert all(result["pass_fail"] == "pass" for result in results)


def test_run_and_save_barge_in_evaluation_writes_reports(tmp_path) -> None:
    results, metrics = run_and_save_barge_in_evaluation(output_dir=tmp_path)

    assert len(results) == 5
    assert metrics["pass_rate"] == 100.0
    assert (tmp_path / "barge_in_eval_results.csv").exists()
    assert (tmp_path / "barge_in_latency_summary.csv").exists()
