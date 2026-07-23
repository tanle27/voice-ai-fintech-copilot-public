from src.evaluation.livekit_voice_eval import (
    compute_livekit_voice_eval_metrics,
    run_and_save_livekit_voice_evaluation,
    run_livekit_voice_evaluation_cases,
)


def test_livekit_voice_eval_scores_vietnamese_cases() -> None:
    results = run_livekit_voice_evaluation_cases()
    metrics = compute_livekit_voice_eval_metrics(results)

    assert len(results) == 8
    assert metrics["total_tests"] == 8
    assert metrics["failed"] == 0
    assert metrics["pass_rate"] == 100.0
    assert metrics["escalation_correctness_rate"] == 100.0
    assert metrics["guardrail_pass_rate"] == 100.0
    assert metrics["average_total_turn_ms"] >= 0
    assert all(result["pass_fail"] == "pass" for result in results)


def test_run_and_save_livekit_voice_evaluation_writes_reports(tmp_path) -> None:
    results, metrics = run_and_save_livekit_voice_evaluation(output_dir=tmp_path)

    assert len(results) == 8
    assert metrics["pass_rate"] == 100.0
    assert (tmp_path / "livekit_voice_eval_results.csv").exists()
    assert (tmp_path / "livekit_voice_latency_summary.csv").exists()
