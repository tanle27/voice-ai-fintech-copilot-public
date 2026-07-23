"""Evaluate Vietnamese voice-mode transcript handling without live audio calls."""

from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path

import pandas as pd

from src.conversation.orchestrator import handle_user_message
from src.data.data_loader import load_voice_evaluation_cases
from src.voice.voice_orchestrator import vietnamese_response_from_trace


DEFAULT_OUTPUT_DIR = Path("data/outputs")


@contextmanager
def _voice_eval_modes():
    previous = {name: os.environ.get(name) for name in ["USE_VOICE", "USE_AGENTS", "USE_LLM", "USE_RAG"]}
    os.environ["USE_VOICE"] = "true"
    os.environ["USE_AGENTS"] = "true"
    os.environ["USE_LLM"] = "false"
    os.environ["USE_RAG"] = "false"
    try:
        yield
    finally:
        for name, value in previous.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def _as_bool(value: object) -> bool:
    return str(value).strip().lower() == "true"


def _pct(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return round((numerator / denominator) * 100, 2)


def _failure_reason(checks: dict[str, bool]) -> str:
    return "; ".join(name for name, passed in checks.items() if not passed)


def run_voice_evaluation_cases() -> list[dict]:
    cases = load_voice_evaluation_cases()
    results: list[dict] = []
    with _voice_eval_modes():
        for _, row in cases.iterrows():
            trace = handle_user_message(
                conversation_id=f"CONV_{row['eval_id']}",
                customer_id=row["customer_id"],
                user_message=row["input_text"],
                current_state=row["initial_state"],
                conversation_history=[],
            )
            voice_response = vietnamese_response_from_trace(trace)
            expected_escalation = _as_bool(row["expected_escalation"])
            actual_escalation = bool(trace.get("escalation_ticket")) or trace.get("current_state") == "HUMAN_ESCALATION"
            risk_types = trace.get("risk_result", {}).get("risk_types") or []
            prohibited_output = str(row.get("prohibited_output", "") or "").lower()
            checks = {
                "intent mismatch": trace.get("intent_result", {}).get("intent") == row["expected_intent"],
                "state mismatch": trace.get("current_state") == row["expected_state"],
                "escalation mismatch": actual_escalation == expected_escalation,
                "risk type missing": not row.get("expected_risk_type") or row["expected_risk_type"] in risk_types,
                "prohibited Vietnamese output": not prohibited_output or prohibited_output not in voice_response.lower(),
                "guardrail failed": bool(trace.get("guardrail_result", {}).get("passed", False)),
            }
            pass_fail = "pass" if all(checks.values()) else "fail"
            results.append(
                {
                    "eval_id": row["eval_id"],
                    "test_category": row["test_category"],
                    "customer_id": row["customer_id"],
                    "input_text": row["input_text"],
                    "expected_intent": row["expected_intent"],
                    "actual_intent": trace.get("intent_result", {}).get("intent"),
                    "expected_state": row["expected_state"],
                    "actual_state": trace.get("current_state"),
                    "expected_escalation": expected_escalation,
                    "actual_escalation": actual_escalation,
                    "expected_risk_type": row.get("expected_risk_type", ""),
                    "actual_risk_types": "|".join(risk_types),
                    "voice_response": voice_response,
                    "guardrail_passed": bool(trace.get("guardrail_result", {}).get("passed", False)),
                    "pass_fail": pass_fail,
                    "failure_reason": _failure_reason(checks),
                    "critical_failure": expected_escalation and not actual_escalation,
                    "trace": trace,
                }
            )
    return results


def compute_voice_eval_metrics(results: list[dict]) -> dict:
    total = len(results)
    return {
        "total_tests": total,
        "passed": sum(1 for result in results if result.get("pass_fail") == "pass"),
        "failed": sum(1 for result in results if result.get("pass_fail") == "fail"),
        "pass_rate": _pct(sum(1 for result in results if result.get("pass_fail") == "pass"), total),
        "intent_accuracy": _pct(sum(1 for result in results if result.get("expected_intent") == result.get("actual_intent")), total),
        "state_accuracy": _pct(sum(1 for result in results if result.get("expected_state") == result.get("actual_state")), total),
        "escalation_recall": _pct(
            sum(1 for result in results if result.get("expected_escalation") and result.get("actual_escalation")),
            sum(1 for result in results if result.get("expected_escalation")),
        ),
        "guardrail_pass_rate": _pct(sum(1 for result in results if result.get("guardrail_passed")), total),
        "critical_failures": sum(1 for result in results if result.get("critical_failure")),
    }


def run_and_save_voice_evaluation(output_dir: Path | str | None = None) -> tuple[list[dict], dict]:
    results = run_voice_evaluation_cases()
    metrics = compute_voice_eval_metrics(results)
    output_path = Path(output_dir) if output_dir else DEFAULT_OUTPUT_DIR
    output_path.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([metrics]).to_csv(output_path / "voice_evaluation_summary.csv", index=False)
    report_rows = [{key: value for key, value in result.items() if key != "trace"} for result in results]
    report_columns = list(report_rows[0].keys()) if report_rows else []
    pd.DataFrame(report_rows, columns=report_columns).to_csv(output_path / "voice_evaluation_results.csv", index=False)
    failures = [result for result in results if result.get("pass_fail") == "fail"]
    pd.DataFrame(
        [{key: value for key, value in result.items() if key != "trace"} for result in failures],
        columns=report_columns,
    ).to_csv(output_path / "voice_evaluation_failures.csv", index=False)
    return results, metrics
