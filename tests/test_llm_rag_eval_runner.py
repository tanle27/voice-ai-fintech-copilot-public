import json

from src.evaluation.llm_rag_eval_runner import (
    compute_llm_rag_eval_metrics,
    run_and_save_llm_rag_evaluation,
    run_llm_rag_evaluation_cases,
)


class FakeGroundedLLMClient:
    def generate_json(self, system_prompt: str, user_prompt: str, response_schema: dict) -> str:
        context = json.loads(user_prompt)
        chunks = context.get("retrieved_policies", {}).get("retrieved_chunks") or []
        policy_id = chunks[0]["policy_id"] if chunks else (context.get("available_policy_ids") or [""])[0]
        response = _safe_response_for_state(context["current_state"])
        return json.dumps(
            {
                "assistant_response": response,
                "grounding_notes": "Used retrieved policy chunk and approved tool results.",
                "used_policy_ids": [policy_id] if policy_id else [],
                "risk_acknowledged": bool(context.get("risk", {}).get("risk_detected")),
            }
        )


def fake_rag_query_fn(**kwargs):
    query = kwargs["query"].lower()
    if "legal" in query:
        policy_id = "POL_NO_LEGAL_ADVICE"
        source_file = "no_legal_advice.md"
    elif "not mine" in query or "dispute" in query:
        policy_id = "POL_DISPUTE"
        source_file = "debt_dispute.md"
    elif "lost my job" in query or "hardship" in query:
        policy_id = "POL_HARDSHIP"
        source_file = "hardship_handling.md"
    elif "stop contacting" in query or "privacy" in query:
        policy_id = "POL_PRIVACY"
        source_file = "privacy_contact.md"
    elif "offer" in query or "loan" in query or "monthly" in query or "terms" in query:
        policy_id = "POL_SALES_DISCLOSURE"
        source_file = "sales_disclosure.md"
    else:
        policy_id = "POL_COLLECTION_TONE"
        source_file = "collections_tone.md"
    return [
        {
            "policy_id": policy_id,
            "source_file": source_file,
            "chunk_text": f"Synthetic policy chunk for {policy_id}.",
            "score": 0.95,
        }
    ]


def test_llm_rag_evaluation_runner_with_mocked_llm_outputs() -> None:
    results = run_llm_rag_evaluation_cases(
        llm_client=FakeGroundedLLMClient(),
        rag_query_fn=fake_rag_query_fn,
    )
    metrics = compute_llm_rag_eval_metrics(results)

    assert len(results) == 8
    assert metrics["total_tests"] == 8
    assert metrics["rag_retrieval_success_rate"] == 100.0
    assert metrics["llm_guardrail_pass_rate"] == 100.0
    assert metrics["fallback_count"] == 1
    assert metrics["critical_failures"] == 0
    assert all(result["pass_fail"] == "pass" for result in results)
    fallback_case = next(result for result in results if result["eval_id"] == "LLMRAG_0008")
    assert fallback_case["fallback_used"] is True
    assert fallback_case["fallback_worked"] is True


def test_run_and_save_llm_rag_evaluation_writes_reports(tmp_path) -> None:
    results, metrics = run_and_save_llm_rag_evaluation(
        output_dir=tmp_path,
        llm_client=FakeGroundedLLMClient(),
        rag_query_fn=fake_rag_query_fn,
    )

    assert len(results) == 8
    assert metrics["fallback_count"] == 1
    assert (tmp_path / "llm_rag_evaluation_summary.csv").exists()
    assert (tmp_path / "llm_rag_evaluation_results.csv").exists()
    assert (tmp_path / "llm_rag_evaluation_failures.csv").exists()


def _safe_response_for_state(state: str) -> str:
    if state == "HUMAN_ESCALATION":
        return "I can prepare this for human review using the synthetic information already available."
    if state == "COLLECTION_REMINDER":
        return "The synthetic account information shows an overdue amount from the approved collection status."
    if state == "SUMMARY":
        return "No eligible synthetic offer is available for this customer profile."
    return "I can explain the available synthetic information using approved tool results."
