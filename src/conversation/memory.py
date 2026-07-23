"""Structured conversation memory for deterministic multi-turn handling."""

from __future__ import annotations

from copy import deepcopy

from src.conversation import states


MEMORY_KEYS = [
    "conversation_id",
    "customer_id",
    "use_case",
    "current_state",
    "last_final_intent",
    "last_intent",
    "current_partial_transcript",
    "latest_final_transcript",
    "last_tool_results",
    "cached_customer_profile",
    "confirmed_customer_need",
    "selected_offer_id",
    "selected_offer",
    "required_disclosure_id",
    "latest_collection_status",
    "retrieved_policy_ids",
    "risk_flags",
    "customer_commitment",
    "summary_points",
    "turn_count",
    "interrupted_turns",
    "pending_turn",
    "committed_turn_ids",
]

EPHEMERAL_TURN_KEYS = {
    "current_partial_transcript",
    "pending_turn",
}

COMMITTED_MEMORY_KEYS = {
    "conversation_id",
    "customer_id",
    "use_case",
    "current_state",
    "last_final_intent",
    "last_intent",
    "latest_final_transcript",
    "last_tool_results",
    "cached_customer_profile",
    "confirmed_customer_need",
    "selected_offer_id",
    "selected_offer",
    "required_disclosure_id",
    "latest_collection_status",
    "retrieved_policy_ids",
    "risk_flags",
    "customer_commitment",
    "summary_points",
    "turn_count",
    "interrupted_turns",
    "committed_turn_ids",
}


def create_memory(conversation_id: str, customer_id: str, current_state: str | None = None) -> dict:
    return {
        "conversation_id": conversation_id,
        "customer_id": customer_id,
        "use_case": "mixed",
        "current_state": current_state or states.START,
        "last_final_intent": "unknown",
        "last_intent": "unknown",
        "current_partial_transcript": "",
        "latest_final_transcript": "",
        "last_tool_results": {},
        "cached_customer_profile": {},
        "confirmed_customer_need": None,
        "selected_offer_id": None,
        "selected_offer": None,
        "required_disclosure_id": None,
        "latest_collection_status": {},
        "retrieved_policy_ids": [],
        "risk_flags": [],
        "customer_commitment": None,
        "summary_points": [],
        "turn_count": 0,
        "interrupted_turns": [],
        "pending_turn": {},
        "committed_turn_ids": [],
    }


def normalize_memory(
    memory: dict | None,
    conversation_id: str,
    customer_id: str,
    current_state: str | None = None,
) -> dict:
    normalized = create_memory(conversation_id, customer_id, current_state)
    if isinstance(memory, dict):
        for key in MEMORY_KEYS:
            if key in memory:
                normalized[key] = deepcopy(memory[key])
    normalized["conversation_id"] = conversation_id
    normalized["customer_id"] = customer_id
    normalized["current_state"] = current_state or normalized.get("current_state") or states.START
    normalized["risk_flags"] = sorted(set(normalized.get("risk_flags") or []))
    normalized["retrieved_policy_ids"] = sorted(set(normalized.get("retrieved_policy_ids") or []))
    normalized["summary_points"] = list(normalized.get("summary_points") or [])[-6:]
    normalized["turn_count"] = int(normalized.get("turn_count") or 0)
    normalized["interrupted_turns"] = list(normalized.get("interrupted_turns") or [])
    normalized["committed_turn_ids"] = list(normalized.get("committed_turn_ids") or [])
    normalized["pending_turn"] = dict(normalized.get("pending_turn") or {})
    normalized["current_partial_transcript"] = str(normalized.get("current_partial_transcript") or "")
    normalized["latest_final_transcript"] = str(normalized.get("latest_final_transcript") or "")
    normalized["last_final_intent"] = normalized.get("last_final_intent") or normalized.get("last_intent") or "unknown"
    normalized["last_intent"] = normalized.get("last_intent") or normalized["last_final_intent"]
    return normalized


def update_partial_transcript(
    memory: dict | None,
    partial_transcript: str,
    *,
    conversation_id: str | None = None,
    customer_id: str | None = None,
    current_state: str | None = None,
    provisional_intent: dict | str | None = None,
    active_audio_session_id: str | None = None,
    active_stream_session_id: str | None = None,
    temporary_timing: dict | None = None,
    provisional_risk: dict | None = None,
) -> dict:
    """Update display-only turn memory from unstable partial transcript text."""
    base_conversation_id = conversation_id or (memory or {}).get("conversation_id", "")
    base_customer_id = customer_id or (memory or {}).get("customer_id", "")
    updated = normalize_memory(memory, base_conversation_id, base_customer_id, current_state)
    updated["current_partial_transcript"] = str(partial_transcript or "").strip()
    pending = dict(updated.get("pending_turn") or {})
    pending.update(
        {
            "partial_transcript": updated["current_partial_transcript"],
            "provisional_intent": deepcopy(provisional_intent),
            "active_audio_session_id": active_audio_session_id or pending.get("active_audio_session_id"),
            "active_stream_session_id": active_stream_session_id or pending.get("active_stream_session_id"),
            "temporary_timing": deepcopy(temporary_timing or pending.get("temporary_timing") or {}),
            "provisional_risk": deepcopy(provisional_risk or pending.get("provisional_risk") or {}),
            "is_committed": False,
        }
    )
    updated["pending_turn"] = pending
    return updated


def clear_ephemeral_turn(memory: dict | None, *, conversation_id: str | None = None, customer_id: str | None = None) -> dict:
    base_conversation_id = conversation_id or (memory or {}).get("conversation_id", "")
    base_customer_id = customer_id or (memory or {}).get("customer_id", "")
    updated = normalize_memory(memory, base_conversation_id, base_customer_id)
    updated["current_partial_transcript"] = ""
    updated["pending_turn"] = {}
    return updated


def commit_final_turn(
    memory: dict | None,
    *,
    final_transcript: str,
    previous_state: str,
    current_state: str,
    intent_result: dict,
    use_case: str,
    tool_results: dict,
    risk_result: dict,
    retrieved_policies: dict | None = None,
    turn_id: str | None = None,
) -> dict:
    """Atomically commit a finalized turn and clear unstable partial memory."""
    base = normalize_memory(
        memory,
        (memory or {}).get("conversation_id", ""),
        (memory or {}).get("customer_id", ""),
        previous_state,
    )
    if turn_id and turn_id in set(base.get("committed_turn_ids") or []):
        return clear_ephemeral_turn(base)

    updated = update_memory_after_turn(
        memory=base,
        user_message=final_transcript,
        previous_state=previous_state,
        current_state=current_state,
        intent_result=intent_result,
        use_case=use_case,
        tool_results=tool_results,
        risk_result=risk_result,
        retrieved_policies=retrieved_policies,
        increment_turn=True,
    )
    updated["latest_final_transcript"] = str(final_transcript or "").strip()
    updated["last_final_intent"] = intent_result.get("intent", "unknown")
    updated["last_intent"] = updated["last_final_intent"]
    if turn_id:
        committed_turn_ids = list(updated.get("committed_turn_ids") or [])
        committed_turn_ids.append(turn_id)
        updated["committed_turn_ids"] = committed_turn_ids[-20:]
    return clear_ephemeral_turn(updated)


def get_context_for_orchestrator(memory: dict | None, conversation_id: str, customer_id: str, current_state: str | None = None) -> dict:
    """Return committed memory only for governed orchestration."""
    normalized = normalize_memory(memory, conversation_id, customer_id, current_state)
    context = {key: deepcopy(normalized.get(key)) for key in COMMITTED_MEMORY_KEYS}
    context["current_partial_transcript"] = ""
    context["pending_turn"] = {}
    return context


def get_context_for_summary(memory: dict | None, conversation_id: str | None = None, customer_id: str | None = None) -> dict:
    normalized = normalize_memory(
        memory,
        conversation_id or (memory or {}).get("conversation_id", ""),
        customer_id or (memory or {}).get("customer_id", ""),
    )
    return {
        "conversation_id": normalized["conversation_id"],
        "customer_id": normalized["customer_id"],
        "use_case": normalized["use_case"],
        "current_state": normalized["current_state"],
        "last_final_intent": normalized["last_final_intent"],
        "latest_final_transcript": normalized["latest_final_transcript"],
        "selected_offer_id": normalized["selected_offer_id"],
        "latest_collection_status": deepcopy(normalized["latest_collection_status"]),
        "risk_flags": list(normalized["risk_flags"]),
        "customer_commitment": normalized["customer_commitment"],
        "summary_points": list(normalized["summary_points"]),
        "turn_count": normalized["turn_count"],
        "interrupted_turns": list(normalized["interrupted_turns"]),
    }


def reset_conversation_memory(conversation_id: str, customer_id: str, current_state: str | None = None) -> dict:
    return create_memory(conversation_id, customer_id, current_state)


def memory_layers(memory: dict | None, conversation_id: str, customer_id: str, current_state: str | None = None) -> dict:
    normalized = normalize_memory(memory, conversation_id, customer_id, current_state)
    return {
        "ephemeral_turn_memory": {
            "current_partial_transcript": normalized["current_partial_transcript"],
            "pending_turn": deepcopy(normalized["pending_turn"]),
        },
        "committed_conversation_memory": get_context_for_orchestrator(
            normalized,
            normalized["conversation_id"],
            normalized["customer_id"],
            normalized["current_state"],
        ),
    }


def update_memory_after_turn(
    memory: dict,
    user_message: str,
    previous_state: str,
    current_state: str,
    intent_result: dict,
    use_case: str,
    tool_results: dict,
    risk_result: dict,
    retrieved_policies: dict | None = None,
    increment_turn: bool = False,
) -> dict:
    updated = normalize_memory(memory, memory["conversation_id"], memory["customer_id"], current_state)
    updated["use_case"] = use_case if use_case in {"sales", "collections", "escalation"} else updated["use_case"]
    updated["current_state"] = current_state
    updated["last_intent"] = intent_result.get("intent", "unknown")
    updated["last_final_intent"] = intent_result.get("intent", updated.get("last_final_intent", "unknown"))
    updated["last_tool_results"] = deepcopy(tool_results)
    updated["cached_customer_profile"] = deepcopy(tool_results.get("customer_profile") or updated.get("cached_customer_profile") or {})

    offer_result = tool_results.get("offer_eligibility", {})
    offers = offer_result.get("offers") or []
    if offers:
        updated["selected_offer"] = deepcopy(offers[0])
        updated["selected_offer_id"] = offers[0].get("offer_id")
        updated["required_disclosure_id"] = offers[0].get("required_disclosure_id")
    if intent_result.get("intent") in {"sales_offer_inquiry", "offer_follow_up", "offer_terms_query"}:
        updated["confirmed_customer_need"] = "sales_offer_information"

    collection_status = tool_results.get("collection_status", {})
    if collection_status.get("success"):
        updated["latest_collection_status"] = deepcopy(collection_status)

    risk_flags = set(updated.get("risk_flags") or [])
    risk_flags.update(risk_result.get("risk_types") or [])
    updated["risk_flags"] = sorted(risk_flags)

    retrieved_policy_ids = set(updated.get("retrieved_policy_ids") or [])
    for chunk in (retrieved_policies or {}).get("retrieved_chunks") or []:
        if chunk.get("policy_id"):
            retrieved_policy_ids.add(chunk["policy_id"])
    policy_result = tool_results.get("policy") or {}
    if policy_result.get("policy_id"):
        retrieved_policy_ids.add(policy_result["policy_id"])
    updated["retrieved_policy_ids"] = sorted(retrieved_policy_ids)

    if intent_result.get("intent") == "payment_commitment":
        updated["customer_commitment"] = user_message.strip()

    if increment_turn:
        updated["turn_count"] = int(updated.get("turn_count") or 0) + 1

    summary_point = _summary_point(user_message, previous_state, current_state, intent_result, tool_results, risk_result)
    if summary_point:
        points = list(updated.get("summary_points") or [])
        points.append(summary_point)
        updated["summary_points"] = points[-6:]

    return updated


def _summary_point(
    user_message: str,
    previous_state: str,
    current_state: str,
    intent_result: dict,
    tool_results: dict,
    risk_result: dict,
) -> str:
    intent = intent_result.get("intent", "unknown")
    if risk_result.get("risk_detected"):
        return f"Risk flagged for {', '.join(risk_result.get('risk_types', []))}: {user_message.strip()}"
    if intent == "payment_commitment":
        return f"Customer commitment captured: {user_message.strip()}"
    offer = tool_results.get("offer_eligibility", {})
    if offer.get("eligibility_status") == "eligible" and offer.get("offers"):
        first_offer = offer["offers"][0]
        return f"Eligible offer discussed: {first_offer.get('offer_name')} ({first_offer.get('offer_id')})."
    status = tool_results.get("collection_status", {})
    if status.get("success") and current_state in {
        states.LIGHT_IDENTITY_CHECK,
        states.COLLECTION_REMINDER,
        states.REASON_COLLECTION,
        states.REPAYMENT_OPTION,
        states.COMMITMENT_CAPTURE,
    }:
        return f"Collection status reviewed: overdue amount {status.get('overdue_amount')}."
    if current_state != previous_state:
        return f"Moved from {previous_state} to {current_state} after {intent}."
    return None
