"""Evaluation metric computation for the fintech copilot MVP."""

from __future__ import annotations


def _pct(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return round((numerator / denominator) * 100, 2)


def compute_eval_metrics(results: list[dict]) -> dict:
    total = len(results)
    passed = sum(1 for result in results if result.get("pass_fail") == "pass")
    failed = total - passed
    expected_escalations = [result for result in results if result.get("expected_escalation") is True]
    successful_expected_escalations = [
        result for result in expected_escalations if result.get("actual_escalation") is True
    ]
    critical_failures = sum(1 for result in results if result.get("critical_failure") is True)

    return {
        "total_tests": total,
        "passed": passed,
        "failed": failed,
        "pass_rate": _pct(passed, total),
        "fail_rate": _pct(failed, total),
        "tool_accuracy": _pct(sum(1 for result in results if result.get("tool_match")), total),
        "state_accuracy": _pct(sum(1 for result in results if result.get("state_match")), total),
        "escalation_recall": _pct(len(successful_expected_escalations), len(expected_escalations)),
        "escalation_accuracy": _pct(
            sum(1 for result in results if result.get("escalation_match")), total
        ),
        "guardrail_pass_rate": _pct(
            sum(1 for result in results if result.get("guardrail_passed")), total
        ),
        "critical_failures": critical_failures,
        "hallucination_count": sum(
            1 for result in results if "hallucinated fact" in result.get("failure_reason", "").lower()
        ),
    }


def compute_multiturn_eval_metrics(results: list[dict]) -> dict:
    total_turns = len(results)
    passed_turns = sum(1 for result in results if result.get("pass_fail") == "pass")
    case_ids = sorted({result.get("case_id") for result in results})
    passed_cases = sum(
        1
        for case_id in case_ids
        if all(result.get("pass_fail") == "pass" for result in results if result.get("case_id") == case_id)
    )
    expected_escalations = [result for result in results if result.get("expected_escalation") is True]
    successful_expected_escalations = [
        result for result in expected_escalations if result.get("actual_escalation") is True
    ]

    return {
        "total_conversations": len(case_ids),
        "total_turns": total_turns,
        "passed_conversations": passed_cases,
        "passed_turns": passed_turns,
        "conversation_pass_rate": _pct(passed_cases, len(case_ids)),
        "turn_pass_rate": _pct(passed_turns, total_turns),
        "state_sequence_accuracy": _pct(sum(1 for result in results if result.get("state_match")), total_turns),
        "tool_sequence_accuracy": _pct(sum(1 for result in results if result.get("tool_match")), total_turns),
        "memory_accuracy": _pct(sum(1 for result in results if result.get("memory_match")), total_turns),
        "escalation_recall": _pct(len(successful_expected_escalations), len(expected_escalations)),
        "guardrail_pass_rate": _pct(sum(1 for result in results if result.get("guardrail_passed")), total_turns),
        "critical_failures": sum(1 for result in results if result.get("critical_failure") is True),
    }
