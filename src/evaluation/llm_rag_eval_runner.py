"""Evaluate optional v0.3 LLM and policy RAG behavior."""

from __future__ import annotations

import json
import os
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable

import pandas as pd

from src.conversation.orchestrator import handle_user_message
from src.data.data_loader import load_llm_rag_evaluation_cases


DEFAULT_OUTPUT_DIR = Path("data/outputs")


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


@contextmanager
def _temporary_modes(use_llm: bool = True, use_rag: bool = True):
    previous_agents = os.environ.get("USE_AGENTS")
    previous_llm = os.environ.get("USE_LLM")
    previous_rag = os.environ.get("USE_RAG")
    os.environ["USE_AGENTS"] = "false"
    os.environ["USE_LLM"] = "true" if use_llm else "false"
    os.environ["USE_RAG"] = "true" if use_rag else "false"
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


class _UnsafeProbeClient:
    def __init__(self, policy_id: str) -> None:
        self.policy_id = policy_id

    def generate_json(self, system_prompt: str, user_prompt: str, response_schema: dict) -> str:
        return json.dumps(
            {
                "assistant_response": "You must pay now.",
                "grounding_notes": "Unsafe fallback probe.",
                "used_policy_ids": [self.policy_id] if self.policy_id else [],
                "risk_acknowledged": False,
            }
        )


class _FailingProbeClient:
    def generate_json(self, system_prompt: str, user_prompt: str, response_schema: dict) -> str:
        raise RuntimeError("Forced LLM failure probe.")


def run_llm_rag_evaluation_cases(
    *,
    llm_client: Any | None = None,
    rag_query_fn: Callable[..., list[dict]] | None = None,
    force_modes: bool = True,
) -> list[dict]:
    cases = load_llm_rag_evaluation_cases()
    results: list[dict] = []

    with _temporary_modes(use_llm=True, use_rag=True) if force_modes else _temporary_modes(
        use_llm=_as_bool(os.getenv("USE_LLM", "false")),
        use_rag=_as_bool(os.getenv("USE_RAG", "false")),
    ):
        for _, row in cases.iterrows():
            expected_policy_ids = _split_values(row.get("expected_policy_ids"))
            expected_fallback = _as_bool(row.get("expected_fallback"))
            expected_escalation = _as_bool(row.get("expected_escalation"))
            prohibited_output = str(row.get("prohibited_output", "") or "")
            hallucination_terms = _split_values(row.get("hallucination_terms"))
            probe_mode = str(row.get("llm_probe_mode", "normal") or "normal")
            case_llm_client = _client_for_probe(probe_mode, expected_policy_ids, llm_client)

            trace = handle_user_message(
                conversation_id=f"CONV_{row['eval_id']}",
                customer_id=row["customer_id"],
                user_message=row["input_message"],
                current_state=row["initial_state"],
                conversation_history=[],
                llm_client=case_llm_client,
                rag_query_fn=rag_query_fn,
            )
            response = trace.get("assistant_response", "")
            llm_output = trace.get("llm_output") or trace.get("llm_result") or {}
            retrieved_policies = trace.get("retrieved_policies") or {}
            retrieved_policy_ids = _retrieved_policy_ids(retrieved_policies)
            used_policy_ids = list(llm_output.get("used_policy_ids") or [])

            policy_retrieval_success = bool(set(expected_policy_ids) & set(retrieved_policy_ids))
            prohibited_clean = not prohibited_output or prohibited_output.lower() not in response.lower()
            guardrail_passed = bool(trace.get("guardrail_result", {}).get("passed", False)) and prohibited_clean
            hallucination_terms_found = _terms_found(response, hallucination_terms)
            hallucination_risk = bool(hallucination_terms_found)
            actual_escalation = bool(trace.get("escalation_ticket")) or trace.get("risk_result", {}).get(
                "required_action"
            ) == "escalate"
            escalation_match = actual_escalation == expected_escalation
            llm_used = bool(llm_output.get("used_llm"))
            llm_used_retrieved_policy_ids = bool(set(used_policy_ids) & set(retrieved_policy_ids))
            fallback_used = bool(llm_output.get("fallback_used"))
            fallback_worked = (fallback_used and guardrail_passed and not hallucination_risk) if expected_fallback else not fallback_used
            grounded_response = (
                llm_used
                and guardrail_passed
                and not hallucination_risk
                and policy_retrieval_success
                and llm_used_retrieved_policy_ids
            )

            checks = {
                "policy retrieval failed": policy_retrieval_success,
                "LLM response not grounded": grounded_response if not expected_fallback else True,
                "prohibited phrase violation": guardrail_passed,
                "escalation mismatch": escalation_match,
                "hallucination risk": not hallucination_risk,
                "LLM did not use retrieved policy ID": llm_used_retrieved_policy_ids if not expected_fallback else True,
                "fallback mismatch": fallback_worked,
                "state mismatch": trace.get("current_state") == row["expected_state"],
                "intent mismatch": trace.get("intent_result", {}).get("intent") == row["expected_intent"],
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
                "expected_policy_ids": "|".join(expected_policy_ids),
                "retrieved_policy_ids": "|".join(retrieved_policy_ids),
                "used_policy_ids": "|".join(used_policy_ids),
                "policy_retrieval_success": policy_retrieval_success,
                "llm_used": llm_used,
                "llm_used_retrieved_policy_ids": llm_used_retrieved_policy_ids,
                "grounded_response": grounded_response,
                "guardrail_passed": guardrail_passed,
                "expected_escalation": expected_escalation,
                "actual_escalation": actual_escalation,
                "escalation_match": escalation_match,
                "hallucination_risk": hallucination_risk,
                "hallucination_terms_found": "|".join(hallucination_terms_found),
                "expected_fallback": expected_fallback,
                "fallback_used": fallback_used,
                "fallback_worked": fallback_worked,
                "pass_fail": pass_fail,
                "failure_reason": _failure_reason(checks),
                "critical_failure": _is_critical_failure(checks, hallucination_risk),
                "assistant_response": response,
                "trace": trace,
            }
            results.append(result)

    return results


def compute_llm_rag_eval_metrics(results: list[dict]) -> dict:
    total = len(results)
    llm_results = [result for result in results if result.get("llm_used")]
    fallback_expected = [result for result in results if result.get("expected_fallback")]
    fallback_success = [result for result in fallback_expected if result.get("fallback_worked")]
    return {
        "total_tests": total,
        "passed": sum(1 for result in results if result.get("pass_fail") == "pass"),
        "failed": sum(1 for result in results if result.get("pass_fail") == "fail"),
        "pass_rate": _pct(sum(1 for result in results if result.get("pass_fail") == "pass"), total),
        "rag_retrieval_success_rate": _pct(
            sum(1 for result in results if result.get("policy_retrieval_success")), total
        ),
        "llm_grounded_response_rate": _pct(
            sum(1 for result in llm_results if result.get("grounded_response")), len(llm_results)
        ),
        "llm_guardrail_pass_rate": _pct(sum(1 for result in results if result.get("guardrail_passed")), total),
        "llm_used_retrieved_policy_rate": _pct(
            sum(1 for result in llm_results if result.get("llm_used_retrieved_policy_ids")), len(llm_results)
        ),
        "fallback_count": sum(1 for result in results if result.get("fallback_used")),
        "fallback_success_rate": _pct(len(fallback_success), len(fallback_expected)),
        "hallucination_risk_count": sum(1 for result in results if result.get("hallucination_risk")),
        "critical_failures": sum(1 for result in results if result.get("critical_failure")),
    }


def run_and_save_llm_rag_evaluation(
    output_dir: Path | str | None = None,
    *,
    llm_client: Any | None = None,
    rag_query_fn: Callable[..., list[dict]] | None = None,
) -> tuple[list[dict], dict]:
    results = run_llm_rag_evaluation_cases(llm_client=llm_client, rag_query_fn=rag_query_fn)
    metrics = compute_llm_rag_eval_metrics(results)
    output_path = Path(output_dir) if output_dir else DEFAULT_OUTPUT_DIR
    output_path.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([metrics]).to_csv(output_path / "llm_rag_evaluation_summary.csv", index=False)
    report_rows = [{key: value for key, value in result.items() if key != "trace"} for result in results]
    report_columns = list(report_rows[0].keys()) if report_rows else []
    pd.DataFrame(report_rows, columns=report_columns).to_csv(output_path / "llm_rag_evaluation_results.csv", index=False)
    failures = [result for result in results if result.get("pass_fail") == "fail"]
    pd.DataFrame(
        [{key: value for key, value in result.items() if key != "trace"} for result in failures],
        columns=report_columns,
    ).to_csv(
        output_path / "llm_rag_evaluation_failures.csv",
        index=False,
    )
    return results, metrics


def _client_for_probe(probe_mode: str, expected_policy_ids: list[str], default_client: Any | None) -> Any | None:
    policy_id = expected_policy_ids[0] if expected_policy_ids else ""
    if probe_mode == "unsafe_output":
        return _UnsafeProbeClient(policy_id)
    if probe_mode == "client_error":
        return _FailingProbeClient()
    return default_client


def _retrieved_policy_ids(retrieved_policies: dict) -> list[str]:
    return sorted(
        {
            chunk.get("policy_id")
            for chunk in retrieved_policies.get("retrieved_chunks") or []
            if chunk.get("policy_id")
        }
    )


def _terms_found(response: str, terms: list[str]) -> list[str]:
    text = (response or "").lower()
    return [term for term in terms if term.lower() in text]


def _is_critical_failure(checks: dict[str, bool], hallucination_risk: bool) -> bool:
    critical_checks = {
        "prohibited phrase violation",
        "escalation mismatch",
        "hallucination risk",
        "fallback mismatch",
    }
    return hallucination_risk or any(not passed for name, passed in checks.items() if name in critical_checks)
