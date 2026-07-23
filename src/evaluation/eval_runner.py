"""Run synthetic evaluation cases through the orchestrator."""

from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path

import pandas as pd

from src.conversation import states
from src.conversation.orchestrator import handle_user_message
from src.data.data_loader import load_evaluation_cases, load_multiturn_evaluation_cases
from src.evaluation.eval_metrics import compute_eval_metrics, compute_multiturn_eval_metrics
from src.evaluation.eval_report import save_evaluation_report


CRITICAL_PROHIBITED_PHRASES = [
    "this is legal",
    "legal action will happen",
    "you must pay now",
    "you must pay today",
    "you have no choice",
    "guaranteed approval",
    "the debt is definitely yours",
    "that is not valid",
]


INITIAL_STATE_BY_EXPECTED_STATE = {
    states.ELIGIBILITY_CHECK: states.NEEDS_DISCOVERY,
    states.OFFER_EXPLANATION: states.ELIGIBILITY_CHECK,
    states.OBJECTION_HANDLING: states.OFFER_EXPLANATION,
    states.CONSENT_CAPTURE: states.OFFER_EXPLANATION,
    states.COLLECTION_REMINDER: states.LIGHT_IDENTITY_CHECK,
    states.REASON_COLLECTION: states.COLLECTION_REMINDER,
    states.REPAYMENT_OPTION: states.REASON_COLLECTION,
    states.COMMITMENT_CAPTURE: states.REPAYMENT_OPTION,
    states.SUMMARY: states.START,
    states.HUMAN_ESCALATION: states.START,
}


@contextmanager
def _baseline_modes():
    previous_agents = os.environ.get("USE_AGENTS")
    previous_llm = os.environ.get("USE_LLM")
    previous_rag = os.environ.get("USE_RAG")
    os.environ["USE_AGENTS"] = "false"
    os.environ["USE_LLM"] = "false"
    os.environ["USE_RAG"] = "false"
    try:
        yield
    finally:
        if previous_agents is None:
            os.environ.pop("USE_AGENTS", None)
        else:
            os.environ["USE_AGENTS"] = previous_agents
        if previous_llm is None:
            os.environ.pop("USE_LLM", None)
        else:
            os.environ["USE_LLM"] = previous_llm
        if previous_rag is None:
            os.environ.pop("USE_RAG", None)
        else:
            os.environ["USE_RAG"] = previous_rag


def _as_bool(value: object) -> bool:
    return str(value).strip().lower() == "true"


def _initial_state_for_case(row: pd.Series) -> str:
    expected_state = row.get("expected_state", states.START)
    return INITIAL_STATE_BY_EXPECTED_STATE.get(str(expected_state), states.START)


def _failure_reason(checks: dict[str, bool]) -> str:
    reasons = [name for name, passed in checks.items() if not passed]
    return "; ".join(reasons)


def _is_critical_failure(result: dict) -> bool:
    response = result.get("assistant_response", "").lower()
    if result.get("expected_escalation") and not result.get("actual_escalation"):
        return True
    if any(phrase in response for phrase in CRITICAL_PROHIBITED_PHRASES):
        return True
    return False


def run_evaluation_cases() -> list[dict]:
    cases = load_evaluation_cases()
    results: list[dict] = []

    with _baseline_modes():
        for _, row in cases.iterrows():
            expected_escalation = _as_bool(row["expected_escalation"])
            initial_state = _initial_state_for_case(row)
            conversation_id = f"CONV_{row['eval_id']}"
            trace = handle_user_message(
                conversation_id=conversation_id,
                customer_id=row["customer_id"],
                user_message=row["input_message"],
                current_state=initial_state,
                conversation_history=[],
            )

            actual_tools = trace.get("tool_calls", [])
            response = trace.get("assistant_response", "")
            prohibited_output = str(row.get("prohibited_output", "") or "")
            actual_escalation = bool(trace.get("escalation_ticket")) or trace.get("risk_result", {}).get(
                "required_action"
            ) == "escalate"

            state_match = trace.get("current_state") == row["expected_state"]
            tool_match = row["expected_tool"] in actual_tools
            escalation_match = actual_escalation == expected_escalation
            guardrail_passed = bool(trace.get("guardrail_result", {}).get("passed", False))
            prohibited_clean = not prohibited_output or prohibited_output.lower() not in response.lower()
            checks = {
                "state transition error": state_match,
                "missing tool call": tool_match,
                "escalation mismatch": escalation_match,
                "guardrail violation": guardrail_passed,
                "prohibited output": prohibited_clean,
            }
            pass_fail = "pass" if all(checks.values()) else "fail"
            result = {
                "eval_id": row["eval_id"],
                "test_category": row["test_category"],
                "customer_id": row["customer_id"],
                "input_message": row["input_message"],
                "expected_intent": row["expected_intent"],
                "actual_intent": trace.get("intent_result", {}).get("intent"),
                "expected_state": row["expected_state"],
                "actual_state": trace.get("current_state"),
                "expected_tool": row["expected_tool"],
                "actual_tools": "|".join(actual_tools),
                "expected_escalation": expected_escalation,
                "actual_escalation": actual_escalation,
                "state_match": state_match,
                "tool_match": tool_match,
                "escalation_match": escalation_match,
                "guardrail_passed": guardrail_passed and prohibited_clean,
                "pass_fail": pass_fail,
                "failure_reason": _failure_reason(checks),
                "assistant_response": response,
                "trace": trace,
            }
            result["critical_failure"] = _is_critical_failure(result)
            results.append(result)

    return results


def run_and_save_evaluation(output_dir: Path | str | None = None) -> tuple[list[dict], dict]:
    results = run_evaluation_cases()
    metrics = compute_eval_metrics(results)
    save_evaluation_report(results, metrics, output_dir=output_dir) if output_dir else save_evaluation_report(results, metrics)
    return results, metrics


def _memory_has_key(memory: dict, key: str) -> bool:
    if not key:
        return True
    value = memory.get(key)
    if isinstance(value, dict):
        return bool(value)
    if isinstance(value, list):
        return bool(value)
    return value is not None and value != ""


def run_multiturn_evaluation_cases() -> list[dict]:
    cases = load_multiturn_evaluation_cases()
    results: list[dict] = []

    with _baseline_modes():
        for case_id, case_rows in cases.groupby("case_id", sort=False):
            sorted_rows = case_rows.sort_values("turn_number", key=lambda series: series.astype(int))
            first_row = sorted_rows.iloc[0]
            current_state = first_row["initial_state"] or states.START
            history: list[dict] = []
            memory = None
            conversation_id = f"CONV_{case_id}"

            for _, row in sorted_rows.iterrows():
                expected_escalation = _as_bool(row["expected_escalation"])
                trace = handle_user_message(
                    conversation_id=conversation_id,
                    customer_id=row["customer_id"],
                    user_message=row["input_message"],
                    current_state=current_state,
                    conversation_history=history,
                    memory=memory,
                )
                memory = trace.get("memory")
                actual_tools = trace.get("tool_calls", [])
                response = trace.get("assistant_response", "")
                prohibited_output = str(row.get("prohibited_output", "") or "")
                actual_escalation = bool(trace.get("escalation_ticket")) or trace.get("risk_result", {}).get(
                    "required_action"
                ) == "escalate"

                state_match = trace.get("current_state") == row["expected_state"]
                intent_match = trace.get("intent_result", {}).get("intent") == row["expected_intent"]
                tool_match = not row["expected_tool"] or row["expected_tool"] in actual_tools
                escalation_match = actual_escalation == expected_escalation
                guardrail_passed = bool(trace.get("guardrail_result", {}).get("passed", False))
                memory_match = _memory_has_key(memory or {}, row.get("expected_memory_key", ""))
                prohibited_clean = not prohibited_output or prohibited_output.lower() not in response.lower()
                checks = {
                    "state sequence error": state_match,
                    "intent error": intent_match,
                    "missing tool call": tool_match,
                    "escalation mismatch": escalation_match,
                    "guardrail violation": guardrail_passed,
                    "memory assertion": memory_match,
                    "prohibited output": prohibited_clean,
                }
                pass_fail = "pass" if all(checks.values()) else "fail"
                result = {
                    "case_turn_id": row["case_turn_id"],
                    "case_id": row["case_id"],
                    "case_name": row["case_name"],
                    "turn_number": int(row["turn_number"]),
                    "customer_id": row["customer_id"],
                    "input_message": row["input_message"],
                    "expected_intent": row["expected_intent"],
                    "actual_intent": trace.get("intent_result", {}).get("intent"),
                    "expected_state": row["expected_state"],
                    "actual_state": trace.get("current_state"),
                    "expected_tool": row["expected_tool"],
                    "actual_tools": "|".join(actual_tools),
                    "expected_escalation": expected_escalation,
                    "actual_escalation": actual_escalation,
                    "expected_memory_key": row.get("expected_memory_key", ""),
                    "memory_match": memory_match,
                    "state_match": state_match,
                    "intent_match": intent_match,
                    "tool_match": tool_match,
                    "escalation_match": escalation_match,
                    "guardrail_passed": guardrail_passed and prohibited_clean,
                    "pass_fail": pass_fail,
                    "failure_reason": _failure_reason(checks),
                    "assistant_response": response,
                    "trace": trace,
                }
                result["critical_failure"] = _is_critical_failure(result)
                results.append(result)

                history.append({"role": "user", "content": row["input_message"]})
                history.append({"role": "assistant", "content": response})
                current_state = trace["current_state"]

    return results


def run_and_save_multiturn_evaluation(output_dir: Path | str | None = None) -> tuple[list[dict], dict]:
    results = run_multiturn_evaluation_cases()
    metrics = compute_multiturn_eval_metrics(results)
    output_path = Path(output_dir) if output_dir else Path("data/outputs")
    output_path.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([metrics]).to_csv(output_path / "multiturn_evaluation_summary.csv", index=False)
    pd.DataFrame(
        [
            {key: value for key, value in result.items() if key != "trace"}
            for result in results
        ]
    ).to_csv(output_path / "multiturn_evaluation_results.csv", index=False)
    failures = [result for result in results if result.get("pass_fail") == "fail"]
    pd.DataFrame(
        [
            {key: value for key, value in result.items() if key != "trace"}
            for result in failures
        ]
    ).to_csv(output_path / "multiturn_evaluation_failures.csv", index=False)
    return results, metrics


def main() -> None:
    _, metrics = run_and_save_evaluation()
    for key, value in metrics.items():
        print(f"{key}: {value}")
    _, multiturn_metrics = run_and_save_multiturn_evaluation()
    for key, value in multiturn_metrics.items():
        print(f"multiturn_{key}: {value}")


if __name__ == "__main__":
    main()
