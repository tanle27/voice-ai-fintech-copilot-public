from src.evaluation.agent_eval_runner import (
    compute_agent_eval_metrics,
    run_agent_evaluation_cases,
    run_and_save_agent_evaluation,
)


def test_agent_evaluation_runner_uses_deterministic_cases() -> None:
    results = run_agent_evaluation_cases()
    metrics = compute_agent_eval_metrics(results)

    assert len(results) == 8
    assert metrics["total_tests"] == 8
    assert metrics["agent_routing_accuracy"] == 100.0
    assert metrics["recommended_action_accuracy"] == 100.0
    assert metrics["required_tool_coverage_rate"] == 100.0
    assert metrics["risky_route_success_rate"] == 100.0
    assert metrics["prohibited_action_block_rate"] == 100.0
    assert metrics["final_guardrail_pass_rate"] == 100.0
    assert metrics["critical_failures"] == 0
    assert all(result["pass_fail"] == "pass" for result in results)

    risky_case = next(result for result in results if result["eval_id"] == "AGENT_0003")
    assert risky_case["selected_agent"] == "compliance"
    assert risky_case["recommended_action"] == "support_human_review"
    assert risky_case["actual_risky_route"] is True


def test_run_and_save_agent_evaluation_writes_reports(tmp_path) -> None:
    results, metrics = run_and_save_agent_evaluation(output_dir=tmp_path)

    assert len(results) == 8
    assert metrics["pass_rate"] == 100.0
    assert (tmp_path / "agent_evaluation_summary.csv").exists()
    assert (tmp_path / "agent_evaluation_results.csv").exists()
    assert (tmp_path / "agent_evaluation_failures.csv").exists()
