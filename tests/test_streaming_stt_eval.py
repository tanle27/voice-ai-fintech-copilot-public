from src.evaluation.streaming_stt_eval import (
    compute_streaming_stt_eval_metrics,
    run_and_save_streaming_stt_evaluation,
    run_streaming_stt_evaluation_cases,
)


def test_streaming_stt_eval_scores_vietnamese_cases() -> None:
    results = run_streaming_stt_evaluation_cases()
    metrics = compute_streaming_stt_eval_metrics(results)

    assert len(results) == 8
    assert metrics["total_tests"] == 8
    assert metrics["partial_transcript_availability_rate"] == 100.0
    assert metrics["final_transcript_correctness_rate"] == 100.0
    assert metrics["intent_correctness_rate"] == 100.0
    assert metrics["escalation_correctness_rate"] == 100.0
    assert metrics["average_total_ms"] >= 0
    assert all(result["pass_fail"] == "pass" for result in results)


def test_run_and_save_streaming_stt_evaluation_writes_reports(tmp_path) -> None:
    results, metrics = run_and_save_streaming_stt_evaluation(output_dir=tmp_path)

    assert len(results) == 8
    assert metrics["pass_rate"] == 100.0
    assert (tmp_path / "streaming_stt_eval_results.csv").exists()
    assert (tmp_path / "streaming_stt_latency_summary.csv").exists()
