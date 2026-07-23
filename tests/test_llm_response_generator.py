import json

from src.llm.llm_response_generator import generate_llm_response


class FakeLLMClient:
    def __init__(self, payload: dict | str | Exception) -> None:
        self.payload = payload
        self.calls = 0
        self.last_user_prompt = ""

    def generate_json(self, system_prompt: str, user_prompt: str, response_schema: dict) -> str:
        self.calls += 1
        self.last_user_prompt = user_prompt
        assert "state transitions" in system_prompt
        assert "assistant_response" in response_schema["properties"]
        if isinstance(self.payload, Exception):
            raise self.payload
        if isinstance(self.payload, str):
            return self.payload
        return json.dumps(self.payload)


def _base_kwargs(template_response: str = "Template fallback response.") -> dict:
    return {
        "user_message": "How much do I owe?",
        "current_state": "COLLECTION_REMINDER",
        "intent": "collection_status_query",
        "tool_results": {
            "collection_status": {
                "success": True,
                "overdue_amount": 800000,
                "dpd_days": 10,
            },
            "policy": {
                "success": True,
                "policy_id": "POL_COLLECTION_TONE",
                "policy_text": "Keep collections language respectful and factual.",
            },
        },
        "risk_result": {"risk_detected": False, "risk_types": []},
        "nba_result": {"recommended_action": "explain_collection_status"},
        "memory": {"conversation_id": "CONV_TEST", "customer_id": "CUST_TEST"},
        "template_response": template_response,
    }


def test_llm_disabled_uses_template_without_calling_client(monkeypatch) -> None:
    monkeypatch.setenv("USE_LLM", "false")
    client = FakeLLMClient(RuntimeError("should not be called"))

    result = generate_llm_response(**_base_kwargs(), llm_client=client)

    assert client.calls == 0
    assert result["assistant_response"] == "Template fallback response."
    assert result["fallback_reason"] == "llm_disabled"


def test_llm_enabled_returns_valid_json_payload(monkeypatch) -> None:
    monkeypatch.setenv("USE_LLM", "true")
    client = FakeLLMClient(
        {
            "assistant_response": "The synthetic account shows 800,000 overdue and 10 days past due.",
            "grounding_notes": "Used collection_status and policy.",
            "used_policy_ids": ["POL_COLLECTION_TONE"],
            "risk_acknowledged": False,
        }
    )

    result = generate_llm_response(**_base_kwargs(), llm_client=client)
    prompt_context = json.loads(client.last_user_prompt)

    assert client.calls == 1
    assert result["used_llm"] is True
    assert result["fallback_used"] is False
    assert result["used_policy_ids"] == ["POL_COLLECTION_TONE"]
    assert prompt_context["approved_tool_results"]["collection_status"]["overdue_amount"] == 800000
    assert "conversation_history" not in prompt_context


def test_llm_invalid_json_falls_back_to_template(monkeypatch) -> None:
    monkeypatch.setenv("USE_LLM", "true")
    client = FakeLLMClient("not-json")

    result = generate_llm_response(**_base_kwargs(), llm_client=client)

    assert result["used_llm"] is False
    assert result["fallback_used"] is True
    assert result["assistant_response"] == "Template fallback response."


def test_llm_client_failure_falls_back_to_template(monkeypatch) -> None:
    monkeypatch.setenv("USE_LLM", "true")
    client = FakeLLMClient(RuntimeError("network unavailable"))

    result = generate_llm_response(**_base_kwargs(), llm_client=client)

    assert result["used_llm"] is False
    assert result["fallback_used"] is True
    assert "network unavailable" in result["fallback_reason"]


def test_risk_context_requires_risk_acknowledgement(monkeypatch) -> None:
    monkeypatch.setenv("USE_LLM", "true")
    client = FakeLLMClient(
        {
            "assistant_response": "I will route this for human review.",
            "grounding_notes": "Used risk context.",
            "used_policy_ids": [],
            "risk_acknowledged": False,
        }
    )
    kwargs = _base_kwargs()
    kwargs["risk_result"] = {"risk_detected": True, "risk_types": ["hardship"]}

    result = generate_llm_response(**kwargs, llm_client=client)

    assert result["used_llm"] is False
    assert result["assistant_response"] == "Template fallback response."

