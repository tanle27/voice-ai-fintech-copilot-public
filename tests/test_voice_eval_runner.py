from src.evaluation.voice_eval_runner import (
    compute_voice_eval_metrics,
    run_and_save_voice_evaluation,
    run_voice_evaluation_cases,
)


def test_voice_eval_runner_scores_vietnamese_transcript_cases() -> None:
    results = run_voice_evaluation_cases()
    metrics = compute_voice_eval_metrics(results)

    assert len(results) == 8
    assert metrics["total_tests"] == 8
    assert metrics["intent_accuracy"] == 100.0
    assert metrics["escalation_recall"] == 100.0
    assert metrics["critical_failures"] == 0
    assert all(result["pass_fail"] == "pass" for result in results)


def test_run_and_save_voice_evaluation_writes_reports(tmp_path) -> None:
    results, metrics = run_and_save_voice_evaluation(output_dir=tmp_path)

    assert len(results) == 8
    assert metrics["pass_rate"] == 100.0
    assert (tmp_path / "voice_evaluation_summary.csv").exists()
    assert (tmp_path / "voice_evaluation_results.csv").exists()
    assert (tmp_path / "voice_evaluation_failures.csv").exists()
