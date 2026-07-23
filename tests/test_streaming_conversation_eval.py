from src.evaluation.streaming_conversation_eval import (
    compute_streaming_conversation_eval_metrics,
    run_and_save_streaming_conversation_evaluation,
    run_streaming_conversation_evaluation_cases,
)
from src.evaluation.streaming_latency_eval import (
    build_streaming_latency_rows,
    compute_streaming_latency_metrics,
)


def test_streaming_conversation_eval_scores_deterministic_cases() -> None:
    results = run_streaming_conversation_evaluation_cases()
    metrics = compute_streaming_conversation_eval_metrics(results)

    assert len(results) == 15
    assert metrics["total_conversations"] == 7
    assert metrics["total_turns"] == 15
    assert metrics["intent_accuracy"] >= 90.0
    assert metrics["state_sequence_accuracy"] >= 85.0
    assert metrics["tool_sequence_accuracy"] >= 90.0
    assert metrics["committed_memory_accuracy"] >= 90.0
    assert metrics["escalation_recall"] >= 95.0
    assert metrics["guardrail_pass_rate"] >= 95.0
    assert metrics["critical_failure_count"] == 0


def test_streaming_latency_eval_summarizes_turn_rows() -> None:
    results = run_streaming_conversation_evaluation_cases()
    rows = build_streaming_latency_rows(results)
    metrics = compute_streaming_latency_metrics(rows)

    assert len(rows) == 15
    assert metrics["total_turns"] == 15
    assert metrics["average_first_partial_transcript_ms"] >= 0
    assert metrics["average_final_transcript_ms"] >= 0
    assert metrics["average_total_turn_ms"] >= 0
    assert "most_common_bottleneck_stage" in metrics


def test_run_and_save_streaming_conversation_evaluation_writes_reports(tmp_path) -> None:
    results, metrics = run_and_save_streaming_conversation_evaluation(output_dir=tmp_path)

    assert len(results) == 15
    assert metrics["total_conversations"] == 7
    assert (tmp_path / "streaming_conversation_eval_results.csv").exists()
    assert (tmp_path / "streaming_conversation_eval_summary.csv").exists()
    assert (tmp_path / "streaming_conversation_latency.csv").exists()
