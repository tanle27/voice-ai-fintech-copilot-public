from src.conversation import states
from src.conversation.memory import (
    clear_ephemeral_turn,
    commit_final_turn,
    create_memory,
    get_context_for_orchestrator,
    get_context_for_summary,
    memory_layers,
    reset_conversation_memory,
    update_memory_after_turn,
    update_partial_transcript,
)


def test_memory_tracks_offer_and_summary_points() -> None:
    memory = create_memory("CONV_TEST", "CUST_0001", states.NEEDS_DISCOVERY)

    updated = update_memory_after_turn(
        memory=memory,
        user_message="What are the terms?",
        previous_state=states.NEEDS_DISCOVERY,
        current_state=states.ELIGIBILITY_CHECK,
        intent_result={"intent": "offer_terms_query"},
        use_case="sales",
        tool_results={
            "offer_eligibility": {
                "eligibility_status": "eligible",
                "offers": [
                    {
                        "offer_id": "OFF_0001",
                        "offer_name": "Synthetic Credit Card Offer",
                        "required_disclosure_id": "POL_SALES_DISCLOSURE",
                    }
                ],
            }
        },
        risk_result={"risk_detected": False, "risk_types": []},
    )

    assert updated["selected_offer_id"] == "OFF_0001"
    assert updated["required_disclosure_id"] == "POL_SALES_DISCLOSURE"
    assert updated["summary_points"]


def test_memory_tracks_payment_commitment_and_risk_flags() -> None:
    memory = create_memory("CONV_TEST", "CUST_0002", states.REPAYMENT_OPTION)

    updated = update_memory_after_turn(
        memory=memory,
        user_message="I can pay tomorrow.",
        previous_state=states.REPAYMENT_OPTION,
        current_state=states.COMMITMENT_CAPTURE,
        intent_result={"intent": "payment_commitment"},
        use_case="collections",
        tool_results={},
        risk_result={"risk_detected": True, "risk_types": ["hardship"]},
    )

    assert updated["customer_commitment"] == "I can pay tomorrow."
    assert updated["risk_flags"] == ["hardship"]


def test_partial_transcript_updates_ephemeral_memory_only() -> None:
    memory = create_memory("CONV_STREAM", "CUST_0001", states.START)

    updated = update_partial_transcript(
        memory,
        "Tôi mất việc",
        provisional_intent={"intent": "hardship_claim"},
        active_stream_session_id="SCV_TEST",
        temporary_timing={"first_partial_transcript_ms": 25.0},
        provisional_risk={"risk_detected": True, "risk_types": ["hardship"]},
    )

    assert updated["current_partial_transcript"] == "Tôi mất việc"
    assert updated["pending_turn"]["provisional_intent"]["intent"] == "hardship_claim"
    assert updated["pending_turn"]["provisional_risk"]["risk_types"] == ["hardship"]
    assert updated["turn_count"] == 0
    assert updated["latest_final_transcript"] == ""
    assert updated["risk_flags"] == []
    assert updated["summary_points"] == []
    assert updated["customer_commitment"] is None


def test_final_transcript_commits_once_and_clears_ephemeral_memory() -> None:
    memory = create_memory("CONV_STREAM", "CUST_0001", states.START)
    memory = update_partial_transcript(memory, "Cho tôi biết", provisional_intent="unknown")

    committed = commit_final_turn(
        memory,
        final_transcript="Cho tôi biết thêm về lãi suất.",
        previous_state=states.START,
        current_state=states.OFFER_EXPLANATION,
        intent_result={"intent": "offer_terms_query"},
        use_case="sales",
        tool_results={
            "offer_eligibility": {
                "eligibility_status": "eligible",
                "offers": [
                    {
                        "offer_id": "OFF_0001",
                        "offer_name": "Synthetic Credit Card Offer",
                        "required_disclosure_id": "POL_SALES_DISCLOSURE",
                    }
                ],
            },
            "policy": {"policy_id": "POL_SALES_DISCLOSURE"},
        },
        risk_result={"risk_detected": False, "risk_types": []},
        retrieved_policies={"retrieved_chunks": [{"policy_id": "POL_SALES_DISCLOSURE"}]},
        turn_id="TURN_FINAL_1",
    )
    duplicate = commit_final_turn(
        committed,
        final_transcript="Cho tôi biết thêm về lãi suất.",
        previous_state=states.START,
        current_state=states.OFFER_EXPLANATION,
        intent_result={"intent": "offer_terms_query"},
        use_case="sales",
        tool_results={},
        risk_result={"risk_detected": False, "risk_types": []},
        turn_id="TURN_FINAL_1",
    )

    assert committed["current_partial_transcript"] == ""
    assert committed["pending_turn"] == {}
    assert committed["latest_final_transcript"] == "Cho tôi biết thêm về lãi suất."
    assert committed["last_final_intent"] == "offer_terms_query"
    assert committed["turn_count"] == 1
    assert committed["selected_offer_id"] == "OFF_0001"
    assert committed["retrieved_policy_ids"] == ["POL_SALES_DISCLOSURE"]
    assert duplicate["turn_count"] == 1
    assert len(duplicate["summary_points"]) == len(committed["summary_points"])


def test_customer_commitment_is_stored_only_after_final_commit() -> None:
    memory = create_memory("CONV_PAY", "CUST_0002", states.REPAYMENT_OPTION)
    partial = update_partial_transcript(memory, "Tôi có thể trả ngày mai", provisional_intent="payment_commitment")

    committed = commit_final_turn(
        partial,
        final_transcript="Tôi có thể trả ngày mai.",
        previous_state=states.REPAYMENT_OPTION,
        current_state=states.COMMITMENT_CAPTURE,
        intent_result={"intent": "payment_commitment"},
        use_case="collections",
        tool_results={},
        risk_result={"risk_detected": False, "risk_types": []},
        turn_id="TURN_PAY_1",
    )

    assert partial["customer_commitment"] is None
    assert committed["customer_commitment"] == "Tôi có thể trả ngày mai."
    assert committed["summary_points"][-1].startswith("Customer commitment captured")


def test_hardship_escalation_is_preserved_after_final_commit() -> None:
    memory = create_memory("CONV_RISK", "CUST_0002", states.COLLECTION_REMINDER)
    partial = update_partial_transcript(
        memory,
        "Tôi mất việc",
        provisional_risk={"risk_detected": True, "risk_types": ["hardship"]},
    )

    committed = commit_final_turn(
        partial,
        final_transcript="Tôi mất việc rồi, tháng này không trả được.",
        previous_state=states.COLLECTION_REMINDER,
        current_state=states.HUMAN_ESCALATION,
        intent_result={"intent": "hardship_claim"},
        use_case="escalation",
        tool_results={"escalation_ticket": {"ticket_id": "ESC_SYNTHETIC"}},
        risk_result={"risk_detected": True, "risk_types": ["hardship"], "risk_level": "high"},
        turn_id="TURN_HARDSHIP_1",
    )

    assert partial["risk_flags"] == []
    assert committed["risk_flags"] == ["hardship"]
    assert committed["current_state"] == states.HUMAN_ESCALATION
    assert "Risk flagged for hardship" in committed["summary_points"][-1]


def test_summary_and_orchestrator_context_use_committed_memory_only() -> None:
    memory = create_memory("CONV_SUMMARY", "CUST_0001", states.OFFER_EXPLANATION)
    memory = update_partial_transcript(memory, "Actually my debt is not mine", provisional_intent="debt_dispute")
    memory = commit_final_turn(
        memory,
        final_transcript="Can you summarize this call?",
        previous_state=states.OFFER_EXPLANATION,
        current_state=states.SUMMARY,
        intent_result={"intent": "summary_request"},
        use_case="sales",
        tool_results={},
        risk_result={"risk_detected": False, "risk_types": []},
        turn_id="TURN_SUMMARY_1",
    )

    orchestrator_context = get_context_for_orchestrator(memory, "CONV_SUMMARY", "CUST_0001", states.SUMMARY)
    summary_context = get_context_for_summary(memory)

    assert orchestrator_context["current_partial_transcript"] == ""
    assert orchestrator_context["pending_turn"] == {}
    assert "Actually my debt is not mine" not in "\n".join(summary_context["summary_points"])
    assert summary_context["latest_final_transcript"] == "Can you summarize this call?"


def test_reset_and_clear_ephemeral_memory_layers() -> None:
    memory = create_memory("CONV_RESET", "CUST_0001", states.START)
    memory = update_partial_transcript(memory, "partial text", active_audio_session_id="AUDIO_1")

    cleared = clear_ephemeral_turn(memory)
    reset = reset_conversation_memory("CONV_RESET", "CUST_0001", states.START)
    layers = memory_layers(memory, "CONV_RESET", "CUST_0001", states.START)

    assert layers["ephemeral_turn_memory"]["current_partial_transcript"] == "partial text"
    assert cleared["current_partial_transcript"] == ""
    assert cleared["pending_turn"] == {}
    assert reset["current_partial_transcript"] == ""
    assert reset["pending_turn"] == {}
    assert reset["turn_count"] == 0
