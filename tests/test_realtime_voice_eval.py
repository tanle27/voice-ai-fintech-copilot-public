from src.evaluation.realtime_voice_eval import (
    compute_realtime_voice_eval_metrics,
    run_and_save_realtime_voice_evaluation,
    run_realtime_voice_evaluation_cases,
)


def test_realtime_voice_eval_scores_vietnamese_cases(tmp_path) -> None:
    results = run_realtime_voice_evaluation_cases(output_dir=tmp_path)
    metrics = compute_realtime_voice_eval_metrics(results)

    assert len(results) == 8
    assert metrics["total_tests"] == 8
    assert metrics["failed"] == 0
    assert metrics["escalation_correctness"] == 100.0
    assert metrics["average_total_latency_ms"] >= 0
    assert all(result["pass_fail"] == "pass" for result in results)


def test_run_and_save_realtime_voice_evaluation_writes_reports(tmp_path) -> None:
    results, metrics = run_and_save_realtime_voice_evaluation(output_dir=tmp_path)

    assert len(results) == 8
    assert metrics["pass_rate"] == 100.0
    assert (tmp_path / "realtime_voice_evaluation_summary.csv").exists()
    assert (tmp_path / "realtime_voice_evaluation_results.csv").exists()
    assert (tmp_path / "realtime_voice_evaluation_failures.csv").exists()
