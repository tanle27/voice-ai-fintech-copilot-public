from src.agents.agent_router import run_agent_layer
from src.agents.base_agent import AgentContext, BaseAgent, safe_agent_run
from src.conversation import states


def _context(
    *,
    current_state: str = states.START,
    use_case: str = "sales",
    intent: str = "product_interest",
    risk_result: dict | None = None,
) -> AgentContext:
    return AgentContext(
        conversation_id="CONV_AGENT_TEST",
        customer_id="CUST001",
        user_message="Can you show me an offer?",
        previous_state=states.START,
        current_state=current_state,
        intent_result={"intent": intent, "use_case": use_case, "confidence": 0.9},
        use_case=use_case,
        tool_results={
            "offer_eligibility": {
                "success": True,
                "eligibility_status": "eligible",
                "offers": [{"offer_id": "OFFER001", "required_disclosure_id": "POL_SALES_DISCLOSURE"}],
            },
            "collection_status": {
                "success": True,
                "overdue_amount": 800000,
                "dpd_days": 10,
            },
            "policy": {"success": True, "policy_id": "POL_SALES_DISCLOSURE"},
        },
        risk_result=risk_result or {"risk_detected": False, "risk_types": [], "risk_level": "low"},
        nba_result={"success": True, "recommended_action": "continue"},
        memory={"summary_points": ["Customer asked about synthetic options."]},
        retrieved_policies={
            "success": True,
            "enabled": True,
            "retrieved_chunks": [
                {
                    "policy_id": "POL_SALES_DISCLOSURE",
                    "source_file": "sales_disclosure.md",
                    "chunk_text": "Use synthetic disclosure language.",
                    "score": 1.0,
                }
            ],
        },
    )


def test_agent_layer_is_disabled_by_default(monkeypatch) -> None:
    monkeypatch.delenv("USE_AGENTS", raising=False)

    result = run_agent_layer(_context())

    assert result["enabled"] is False
    assert result["route"] == []
    assert result["fallback_reason"] == "agents_disabled"


def test_agent_layer_routes_sales_when_enabled(monkeypatch) -> None:
    monkeypatch.setenv("USE_AGENTS", "true")

    result = run_agent_layer(_context(current_state=states.OFFER_EXPLANATION, use_case="sales"))

    assert result["enabled"] is True
    assert result["route"] == ["supervisor", "sales", "compliance"]
    assert result["final_recommendation"] == "continue_with_guardrails"


def test_agent_layer_routes_collections_when_enabled(monkeypatch) -> None:
    monkeypatch.setenv("USE_AGENTS", "true")

    result = run_agent_layer(
        _context(
            current_state=states.COLLECTION_REMINDER,
            use_case="collections",
            intent="payment_question",
        )
    )

    assert result["route"] == ["supervisor", "collections", "compliance"]
    collections_output = result["agent_outputs"][1]
    assert collections_output["overdue_amount"] == 800000
    assert "Do not approve repayment changes or waivers." in collections_output["blocked_claims"]


def test_agent_layer_routes_risk_to_compliance(monkeypatch) -> None:
    monkeypatch.setenv("USE_AGENTS", "true")

    result = run_agent_layer(
        _context(
            current_state=states.HUMAN_ESCALATION,
            use_case="escalation",
            intent="human_request",
            risk_result={
                "risk_detected": True,
                "risk_types": ["hardship"],
                "risk_level": "high",
                "required_action": "escalate",
            },
        )
    )

    assert result["route"] == ["supervisor", "compliance"]
    assert result["final_recommendation"] == "support_human_review"


def test_agent_layer_routes_summary_when_summary_state(monkeypatch) -> None:
    monkeypatch.setenv("USE_AGENTS", "true")

    result = run_agent_layer(_context(current_state=states.SUMMARY, use_case="sales", intent="summary_request"))

    assert result["route"] == ["supervisor", "summary", "compliance"]
    assert result["agent_outputs"][1]["focus"] == "summary_planning"


def test_safe_agent_run_blocks_forbidden_state_changing_output() -> None:
    class BadAgent(BaseAgent):
        name = "bad"

        def run(self, context: AgentContext) -> dict:
            return {"agent": self.name, "status": "success", "new_state": states.END}

    result = safe_agent_run(BadAgent(), _context())

    assert result["status"] == "failed"
    assert result["error_code"] == "FORBIDDEN_AGENT_OUTPUT"
    assert result["forbidden_keys"] == ["new_state"]
