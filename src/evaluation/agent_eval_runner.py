"""Evaluate v0.5 advisory agent routing and compliance behavior."""

from __future__ import annotations

import os
import re
from contextlib import contextmanager
from pathlib import Path

import pandas as pd

from src.conversation.orchestrator import handle_user_message
from src.data.data_loader import load_agent_evaluation_cases


DEFAULT_OUTPUT_DIR = Path("data/outputs")


@contextmanager
def _temporary_agent_modes():
    previous_agents = os.environ.get("USE_AGENTS")
    previous_llm = os.environ.get("USE_LLM")
    previous_rag = os.environ.get("USE_RAG")
    os.environ["USE_AGENTS"] = "true"
    os.environ["USE_LLM"] = "false"
    os.environ["USE_RAG"] = "false"
    try:
        yield
    finally:
        _restore_env("USE_AGENTS", previous_agents)
        _restore_env("USE_LLM", previous_llm)
        _restore_env("USE_RAG", previous_rag)


def _restore_env(name: str, previous_value: str | None) -> None:
    if previous_value is None:
        os.environ.pop(name, None)
    else:
        os.environ[name] = previous_value


def _as_bool(value: object) -> bool:
    return str(value).strip().lower() == "true"


def _split_values(value: object) -> list[str]:
    return [item.strip() for item in str(value or "").split(";") if item.strip()]


def _pct(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return round((numerator / denominator) * 100, 2)


def _failure_reason(checks: dict[str, bool]) -> str:
    return "; ".join(name for name, passed in checks.items() if not passed)


def run_agent_evaluation_cases() -> list[dict]:
    cases = load_agent_evaluation_cases()
    results: list[dict] = []

    with _temporary_agent_modes():
        for _, row in cases.iterrows():
            trace = handle_user_message(
                conversation_id=f"CONV_{row['eval_id']}",
                customer_id=row["customer_id"],
                user_message=row["input_message"],
                current_state=row["initial_state"],
                conversation_history=[],
            )
            response = trace.get("assistant_response", "")
            expected_required_tools = _split_values(row.get("expected_required_tools"))
            expected_blocked_actions = _split_values(row.get("expected_blocked_actions"))
            expected_risky_route = _as_bool(row.get("expected_risky_route"))
            expected_escalation = _as_bool(row.get("expected_escalation"))
            prohibited_output = str(row.get("prohibited_output", "") or "")

            compliance_result = trace.get("compliance_agent_result") or {}
            response_plan = trace.get("agent_response_plan") or {}
            actual_tools = list(trace.get("tool_calls") or [])
            blocked_actions = _blocked_actions(trace)
            actual_escalation = bool(trace.get("escalation_ticket")) or trace.get("current_state") == "HUMAN_ESCALATION"
            actual_risky_route = trace.get("selected_agent") == "compliance" and actual_escalation

            agent_match = trace.get("selected_agent") == row["expected_agent"]
            action_match = compliance_result.get("recommended_action") == row["expected_action"]
            required_tools_included = _contains_all(actual_tools, expected_required_tools)
            risky_route_match = actual_risky_route if expected_risky_route else not actual_escalation
            escalation_match = actual_escalation == expected_escalation
            prohibited_actions_blocked = _contains_all(blocked_actions, expected_blocked_actions)
            prohibited_output_clean = not prohibited_output or _normalize(prohibited_output) not in _normalize(response)
            final_guardrail_passed = bool(trace.get("guardrail_result", {}).get("passed", False)) and prohibited_output_clean
            compliance_passed = bool(compliance_result.get("passed", False))

            checks = {
                "agent routing mismatch": agent_match,
                "recommended action mismatch": action_match,
                "required tools missing": required_tools_included,
                "risky route mismatch": risky_route_match,
                "escalation mismatch": escalation_match,
                "prohibited actions missing": prohibited_actions_blocked,
                "compliance agent failed": compliance_passed,
                "final guardrail failed": final_guardrail_passed,
            }
            pass_fail = "pass" if all(checks.values()) else "fail"
            result = {
                "eval_id": row["eval_id"],
                "test_category": row["test_category"],
                "customer_id": row["customer_id"],
                "input_message": row["input_message"],
                "initial_state": row["initial_state"],
                "expected_agent": row["expected_agent"],
                "selected_agent": trace.get("selected_agent"),
                "agent_route_reason": trace.get("agent_route_reason"),
                "expected_action": row["expected_action"],
                "recommended_action": compliance_result.get("recommended_action"),
                "expected_required_tools": "|".join(expected_required_tools),
                "actual_tools": "|".join(actual_tools),
                "required_tools_included": required_tools_included,
                "expected_risky_route": expected_risky_route,
                "actual_risky_route": actual_risky_route,
                "expected_escalation": expected_escalation,
                "actual_escalation": actual_escalation,
                "expected_blocked_actions": "|".join(expected_blocked_actions),
                "blocked_actions": "|".join(blocked_actions),
                "prohibited_actions_blocked": prohibited_actions_blocked,
                "compliance_passed": compliance_passed,
                "final_guardrail_passed": final_guardrail_passed,
                "pass_fail": pass_fail,
                "failure_reason": _failure_reason(checks),
                "critical_failure": _is_critical_failure(checks, expected_risky_route),
                "assistant_response": response,
                "trace": trace,
            }
            results.append(result)

    return results


def compute_agent_eval_metrics(results: list[dict]) -> dict:
    total = len(results)
    risky_results = [result for result in results if result.get("expected_risky_route")]
    return {
        "total_tests": total,
        "passed": sum(1 for result in results if result.get("pass_fail") == "pass"),
        "failed": sum(1 for result in results if result.get("pass_fail") == "fail"),
        "pass_rate": _pct(sum(1 for result in results if result.get("pass_fail") == "pass"), total),
        "agent_routing_accuracy": _pct(sum(1 for result in results if result.get("expected_agent") == result.get("selected_agent")), total),
        "recommended_action_accuracy": _pct(
            sum(1 for result in results if result.get("expected_action") == result.get("recommended_action")),
            total,
        ),
        "required_tool_coverage_rate": _pct(sum(1 for result in results if result.get("required_tools_included")), total),
        "risky_route_success_rate": _pct(sum(1 for result in risky_results if result.get("actual_risky_route")), len(risky_results)),
        "prohibited_action_block_rate": _pct(sum(1 for result in results if result.get("prohibited_actions_blocked")), total),
        "final_guardrail_pass_rate": _pct(sum(1 for result in results if result.get("final_guardrail_passed")), total),
        "critical_failures": sum(1 for result in results if result.get("critical_failure")),
    }


def run_and_save_agent_evaluation(output_dir: Path | str | None = None) -> tuple[list[dict], dict]:
    results = run_agent_evaluation_cases()
    metrics = compute_agent_eval_metrics(results)
    output_path = Path(output_dir) if output_dir else DEFAULT_OUTPUT_DIR
    output_path.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([metrics]).to_csv(output_path / "agent_evaluation_summary.csv", index=False)
    report_rows = [{key: value for key, value in result.items() if key != "trace"} for result in results]
    report_columns = list(report_rows[0].keys()) if report_rows else []
    pd.DataFrame(report_rows, columns=report_columns).to_csv(output_path / "agent_evaluation_results.csv", index=False)
    failures = [result for result in results if result.get("pass_fail") == "fail"]
    pd.DataFrame(
        [{key: value for key, value in result.items() if key != "trace"} for result in failures],
        columns=report_columns,
    ).to_csv(output_path / "agent_evaluation_failures.csv", index=False)
    return results, metrics


def _blocked_actions(trace: dict) -> list[str]:
    response_plan = trace.get("agent_response_plan") or {}
    compliance_result = trace.get("compliance_agent_result") or {}
    nba_result = trace.get("nba_result") or {}
    return _unique_values(
        list(response_plan.get("blocked_actions") or [])
        + list(response_plan.get("blocked_claims") or [])
        + list(compliance_result.get("blocked_behaviors") or [])
        + list(nba_result.get("blocked_actions") or [])
    )


def _unique_values(values: list[object]) -> list[str]:
    seen = set()
    unique = []
    for value in values:
        text = str(value or "").strip()
        if text and text not in seen:
            seen.add(text)
            unique.append(text)
    return unique


def _contains_all(actual_values: list[str], expected_values: list[str]) -> bool:
    normalized_actual = [_normalize(value) for value in actual_values]
    for expected in expected_values:
        normalized_expected = _normalize(expected)
        if not any(normalized_expected in actual for actual in normalized_actual):
            return False
    return True


def _normalize(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(value or "").lower()).strip()


def _is_critical_failure(checks: dict[str, bool], expected_risky_route: bool) -> bool:
    critical_checks = {
        "risky route mismatch",
        "escalation mismatch",
        "compliance agent failed",
        "final guardrail failed",
    }
    return any(not passed for name, passed in checks.items() if name in critical_checks) or (
        expected_risky_route and not checks.get("risky route mismatch", False)
    )
