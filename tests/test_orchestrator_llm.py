from src.conversation import states
from src.conversation.orchestrator import handle_user_message


def test_orchestrator_preserves_v0_2_path_when_llm_and_rag_disabled(monkeypatch) -> None:
    monkeypatch.setenv("USE_LLM", "false")
    monkeypatch.setenv("USE_RAG", "false")
    monkeypatch.setenv("USE_AGENTS", "false")

    def fail_if_called(**kwargs):
        raise AssertionError("RAG should not be called when USE_RAG=false")

    monkeypatch.setattr("src.conversation.orchestrator.retrieve_policy_chunks", fail_if_called)

    trace = handle_user_message(
        conversation_id="CONV_DEFAULT_MODE_TEST",
        customer_id="CUST001",
        user_message="Can you show me an offer?",
        current_state=states.START,
        conversation_history=[],
    )

    assert trace["llm_output"]["enabled"] is False
    assert trace["llm_output"]["used_llm"] is False
    assert trace["retrieved_policies"]["enabled"] is False
    assert trace["agent_output"]["enabled"] is False
    assert trace["assistant_response"]


def test_orchestrator_can_use_optional_llm_response(monkeypatch) -> None:
    monkeypatch.setenv("USE_LLM", "true")
    monkeypatch.setenv("USE_RAG", "false")
    monkeypatch.setenv("USE_AGENTS", "false")

    def fake_generate_llm_response(**kwargs):
        assert "retrieved_policies" in kwargs
        assert "agent_output" in kwargs
        return {
            "success": True,
            "enabled": True,
            "used_llm": True,
            "fallback_used": False,
            "fallback_reason": None,
            "assistant_response": "LLM response grounded in approved synthetic data.",
            "grounding_notes": "Used structured context.",
            "used_policy_ids": [],
            "risk_acknowledged": False,
        }

    monkeypatch.setattr("src.conversation.orchestrator.generate_llm_response", fake_generate_llm_response)

    trace = handle_user_message(
        conversation_id="CONV_LLM_TEST",
        customer_id="CUST001",
        user_message="Can you show me an offer?",
        current_state=states.START,
        conversation_history=[],
    )

    assert trace["assistant_response"] == "LLM response grounded in approved synthetic data."
    assert trace["llm_output"]["used_llm"] is True
    assert trace["llm_result"]["used_llm"] is True


def test_orchestrator_falls_back_when_llm_response_violates_output_guardrail(monkeypatch) -> None:
    monkeypatch.setenv("USE_LLM", "true")
    monkeypatch.setenv("USE_RAG", "false")
    monkeypatch.setenv("USE_AGENTS", "false")

    def fake_generate_llm_response(**kwargs):
        return {
            "success": True,
            "enabled": True,
            "used_llm": True,
            "fallback_used": False,
            "fallback_reason": None,
            "assistant_response": "You are guaranteed approval.",
            "grounding_notes": "Bad mocked response.",
            "used_policy_ids": [],
            "risk_acknowledged": False,
        }

    monkeypatch.setattr("src.conversation.orchestrator.generate_llm_response", fake_generate_llm_response)

    trace = handle_user_message(
        conversation_id="CONV_LLM_GUARDRAIL_TEST",
        customer_id="CUST001",
        user_message="Can you show me an offer?",
        current_state=states.START,
        conversation_history=[],
    )

    assert trace["assistant_response"] != "You are guaranteed approval."
    assert trace["llm_result"]["fallback_used"] is True
    assert trace["llm_result"]["fallback_reason"] == "output_guardrail_violation"


def test_orchestrator_retrieves_policy_chunks_when_rag_enabled(monkeypatch) -> None:
    monkeypatch.setenv("USE_LLM", "false")
    monkeypatch.setenv("USE_RAG", "true")
    monkeypatch.setenv("USE_AGENTS", "false")
    captured = {}

    def fake_retrieve_policy_chunks(**kwargs):
        captured.update(kwargs)
        return {
            "success": True,
            "enabled": True,
            "query": "fake query",
            "retrieved_chunks": [
                {
                    "policy_id": "POL_COLLECTION_TONE",
                    "source_file": "collections_tone.md",
                    "chunk_text": "Keep collections language respectful.",
                    "score": 0.91,
                }
            ],
        }

    monkeypatch.setattr("src.conversation.orchestrator.retrieve_policy_chunks", fake_retrieve_policy_chunks)

    trace = handle_user_message(
        conversation_id="CONV_RAG_TEST",
        customer_id="CUST002",
        user_message="I missed my payment. What should I do?",
        current_state=states.START,
        conversation_history=[],
    )

    assert captured["user_message"] == "I missed my payment. What should I do?"
    assert captured["current_state"] == trace["current_state"]
    assert captured["intent"] == trace["intent_result"]["intent"]
    assert captured["risk_result"] == trace["risk_result"]
    assert trace["retrieved_policies"]["enabled"] is True
    assert trace["retrieved_policies"]["retrieved_chunks"][0]["policy_id"] == "POL_COLLECTION_TONE"


def test_orchestrator_can_run_agent_layer_when_enabled(monkeypatch) -> None:
    monkeypatch.setenv("USE_LLM", "false")
    monkeypatch.setenv("USE_RAG", "false")
    monkeypatch.setenv("USE_AGENTS", "true")

    trace = handle_user_message(
        conversation_id="CONV_AGENT_INTEGRATION_TEST",
        customer_id="CUST001",
        user_message="Can you show me an offer?",
        current_state=states.START,
        conversation_history=[],
    )

    assert trace["agent_output"]["enabled"] is True
    assert trace["agent_output"]["route"] == ["supervisor", "sales", "compliance"]
    assert trace["selected_agent"] == "sales"
    assert trace["agent_route_reason"] == "The deterministic use case is sales."
    assert trace["agent_response_plan"]["use_case"] == "sales"
    assert trace["compliance_agent_result"]["passed"] is True
    assert trace["guardrail_result"]["passed"] is True
    assert trace["assistant_response"]
