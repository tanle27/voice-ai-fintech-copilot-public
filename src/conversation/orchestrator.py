"""Conversation orchestrator for the rule-based MVP."""

from __future__ import annotations

from time import perf_counter
from typing import Any, Callable

from src.agents.agent_router import disabled_agent_trace, is_agents_enabled, run_agent_planning, run_compliance_agent
from src.agents.base_agent import AgentContext
from src.conversation import states
from src.conversation.intent_classifier import classify_intent_with_context
from src.conversation.memory import memory_layers, normalize_memory, update_memory_after_turn
from src.conversation.response_generator import generate_response, generate_safe_fallback
from src.conversation.state_machine import transition_state
from src.guardrails.input_guardrails import check_input_guardrails
from src.guardrails.output_guardrails import check_output_guardrails
from src.llm.llm_response_generator import generate_llm_response
from src.rag.retriever import is_rag_enabled, retrieve_policy_chunks
from src.tools.collection_tools import get_collection_status
from src.tools.customer_tools import get_customer_profile
from src.tools.escalation_tools import create_human_escalation_ticket, detect_escalation_risk
from src.tools.nba_tools import recommend_next_best_action
from src.tools.offer_tools import check_offer_eligibility
from src.tools.policy_tools import get_policy
from src.tools.summary_tools import create_call_summary


def handle_user_message(
    conversation_id: str,
    customer_id: str,
    user_message: str,
    current_state: str,
    conversation_history: list,
    memory: dict | None = None,
    llm_client: Any | None = None,
    rag_query_fn: Callable[..., list[dict]] | None = None,
) -> dict:
    previous_state = current_state or states.START
    tool_calls: list[str] = []
    tool_results: dict = {}
    latency = {
        "intent_classification_ms": 0.0,
        "risk_detection_ms": 0.0,
        "tool_call_ms": 0.0,
        "rag_retrieval_ms": 0.0,
        "agent_response_ms": 0.0,
    }
    memory = normalize_memory(memory, conversation_id, customer_id, previous_state)

    input_guardrail = check_input_guardrails(user_message)
    intent_started_at = perf_counter()
    intent_result = classify_intent_with_context(user_message, previous_state, memory)
    latency["intent_classification_ms"] = _elapsed_ms(intent_started_at)
    profile = _timed_tool_call(latency, get_customer_profile, customer_id)
    tool_calls.append("get_customer_profile")
    tool_results["customer_profile"] = profile

    known_flags = {
        "vulnerability_flag": False,
        "hardship_flag": False,
        "dispute_flag": False,
    }
    risk_started_at = perf_counter()
    risk_result = detect_escalation_risk(
        customer_id=customer_id,
        user_message=user_message,
        current_state=previous_state,
        conversation_history=conversation_history,
        known_flags=known_flags,
    )
    latency["risk_detection_ms"] += _elapsed_ms(risk_started_at)
    tool_calls.append("detect_escalation_risk")

    use_case = intent_result.get("use_case", "unknown")
    if use_case == "unknown" and memory.get("use_case") in {"sales", "collections"}:
        use_case = memory["use_case"]
    elif use_case == "unknown" and previous_state != states.START and previous_state in states.COLLECTIONS_STATES:
        use_case = "collections"
    elif use_case == "unknown":
        use_case = "sales"
    if risk_result.get("risk_detected"):
        use_case = "escalation"

    agent_trace = disabled_agent_trace()
    agents_enabled = is_agents_enabled()
    if agents_enabled:
        agent_trace = run_agent_planning(
            AgentContext(
                conversation_id=conversation_id,
                customer_id=customer_id,
                user_message=user_message,
                previous_state=previous_state,
                current_state=previous_state,
                intent_result=intent_result,
                use_case=use_case,
                tool_results=tool_results,
                risk_result=risk_result,
                nba_result={},
                memory=memory,
                retrieved_policies={},
            )
    )

    response_started_at = perf_counter()
    if use_case == "sales":
        offer_result = _timed_tool_call(latency, check_offer_eligibility, customer_id)
        tool_calls.append("check_offer_eligibility")
        tool_results["offer_eligibility"] = offer_result
        disclosure_id = None
        if offer_result.get("offers"):
            disclosure_id = offer_result["offers"][0].get("required_disclosure_id")
        policy = _timed_tool_call(latency, get_policy, policy_id=disclosure_id or "POL_SALES_DISCLOSURE")
        tool_calls.append("get_policy")
        tool_results["policy"] = policy
    elif use_case == "collections":
        collection_result = _timed_tool_call(latency, get_collection_status, customer_id)
        tool_calls.append("get_collection_status")
        tool_results["collection_status"] = collection_result
        if collection_result.get("success"):
            known_flags["hardship_flag"] = collection_result.get("hardship_flag", False)
            known_flags["dispute_flag"] = collection_result.get("dispute_flag", False)
            if collection_result.get("requires_human_review"):
                risk_started_at = perf_counter()
                risk_result = detect_escalation_risk(
                    customer_id, user_message, previous_state, conversation_history, known_flags
                )
                latency["risk_detection_ms"] += _elapsed_ms(risk_started_at)
                tool_calls.append("detect_escalation_risk")
        policy = _timed_tool_call(latency, get_policy, policy_id="POL_COLLECTION_TONE")
        tool_calls.append("get_policy")
        tool_results["policy"] = policy
    else:
        policy_id = "POL_NO_LEGAL_ADVICE" if "legal" in risk_result.get("risk_types", []) else "POL_HARDSHIP"
        policy = _timed_tool_call(latency, get_policy, policy_id=policy_id)
        tool_calls.append("get_policy")
        tool_results["policy"] = policy

    current_state = transition_state(previous_state, intent_result["intent"], risk_result, tool_results, use_case)
    nba_result = _timed_tool_call(
        latency,
        recommend_next_best_action,
        customer_id=customer_id,
        current_state=current_state,
        use_case=use_case if use_case in {"sales", "collections", "escalation"} else "sales",
        risk_level=risk_result.get("risk_level", "low"),
        latest_intent=intent_result["intent"],
    )
    tool_calls.append("recommend_next_best_action")
    tool_results["next_best_action"] = nba_result

    summary_result = None
    escalation_ticket = None
    messages = list(conversation_history or []) + [{"role": "user", "content": user_message}]
    if current_state in {states.SUMMARY, states.HUMAN_ESCALATION}:
        summary_result = _timed_tool_call(
            latency,
            create_call_summary,
            conversation_id,
            customer_id,
            messages,
            current_state,
            risk_result.get("risk_types", []),
            [{"tool_name": name, "output_ref": name} for name in tool_calls],
        )
        tool_calls.append("create_call_summary")
        tool_results["call_summary"] = summary_result

    if current_state == states.HUMAN_ESCALATION:
        escalation_ticket = _timed_tool_call(
            latency,
            create_human_escalation_ticket,
            conversation_id=conversation_id,
            customer_id=customer_id,
            risk_types=risk_result.get("risk_types", ["operational"]),
            risk_level=risk_result.get("risk_level", "high"),
            escalation_reason=", ".join(risk_result.get("risk_types", ["human review required"])),
            human_team=risk_result.get("human_team") or "Customer Support",
            conversation_summary=(summary_result or {}).get("summary", "Human review required."),
            latest_user_message=user_message,
            current_state=current_state,
            recommended_next_action=nba_result.get("recommended_action", "review_case"),
        )
        tool_calls.append("create_human_escalation_ticket")
        tool_results["escalation_ticket"] = escalation_ticket

    memory = update_memory_after_turn(
        memory=memory,
        user_message=user_message,
        previous_state=previous_state,
        current_state=current_state,
        intent_result=intent_result,
        use_case=use_case,
        tool_results=tool_results,
        risk_result=risk_result,
    )

    rag_started_at = perf_counter()
    retrieved_policies = _retrieve_policies_if_enabled(
        user_message=user_message,
        current_state=current_state,
        intent=intent_result["intent"],
        risk_result=risk_result,
        query_fn=rag_query_fn,
    )
    latency["rag_retrieval_ms"] = _elapsed_ms(rag_started_at)

    template_response = generate_response(
        current_state,
        intent_result["intent"],
        tool_results,
        risk_result,
        nba_result,
        memory=memory,
    )
    llm_result = generate_llm_response(
        user_message=user_message,
        current_state=current_state,
        intent=intent_result["intent"],
        tool_results=tool_results,
        risk_result=risk_result,
        nba_result=nba_result,
        memory=memory,
        template_response=template_response,
        retrieved_policies=retrieved_policies,
        agent_output=agent_trace if agents_enabled else None,
        llm_client=llm_client,
    )
    assistant_response = llm_result["assistant_response"]
    if agents_enabled:
        compliance_agent_result = run_compliance_agent(
            AgentContext(
                conversation_id=conversation_id,
                customer_id=customer_id,
                user_message=user_message,
                previous_state=previous_state,
                current_state=current_state,
                intent_result=intent_result,
                use_case=use_case,
                tool_results=tool_results,
                risk_result=risk_result,
                nba_result=nba_result,
                memory=memory,
                retrieved_policies=retrieved_policies,
                response_plan=agent_trace.get("agent_response_plan") or {},
                final_response=assistant_response,
            )
        )
        agent_outputs = list(agent_trace.get("agent_outputs") or [])
        agent_outputs.append(compliance_agent_result)
        agent_trace = {
            **agent_trace,
            "success": agent_trace.get("success") and compliance_agent_result.get("status") == "success",
            "route": [output.get("agent") for output in agent_outputs],
            "agent_outputs": agent_outputs,
            "compliance_agent_result": compliance_agent_result,
        }

    if agents_enabled and not (agent_trace.get("compliance_agent_result") or {}).get("passed", True):
        assistant_response = template_response
        llm_result = {
            **llm_result,
            "used_llm": False,
            "fallback_used": True,
            "fallback_reason": "compliance_agent_violation",
            "assistant_response": template_response,
        }

    guardrail_result = check_output_guardrails(assistant_response, tool_results, risk_result)
    if not guardrail_result["passed"] and llm_result.get("used_llm"):
        assistant_response = template_response
        llm_result = {
            **llm_result,
            "used_llm": False,
            "fallback_used": True,
            "fallback_reason": "output_guardrail_violation",
            "assistant_response": template_response,
        }
        guardrail_result = check_output_guardrails(assistant_response, tool_results, risk_result)
    if not guardrail_result["passed"]:
        assistant_response = generate_safe_fallback("A guardrail violation was detected.")
        llm_result = {
            **llm_result,
            "assistant_response": assistant_response,
            "fallback_used": True,
            "fallback_reason": llm_result.get("fallback_reason") or "template_guardrail_violation",
        }
    latency["agent_response_ms"] = _elapsed_ms(response_started_at)

    return {
        "assistant_response": assistant_response,
        "previous_state": previous_state,
        "current_state": current_state,
        "intent_result": intent_result,
        "input_guardrail_result": input_guardrail,
        "risk_result": risk_result,
        "tool_calls": tool_calls,
        "tool_results": tool_results,
        "nba_result": nba_result,
        "retrieved_policies": retrieved_policies,
        "selected_agent": agent_trace.get("selected_agent"),
        "agent_route_reason": agent_trace.get("agent_route_reason"),
        "agent_response_plan": agent_trace.get("agent_response_plan") or {},
        "compliance_agent_result": agent_trace.get("compliance_agent_result"),
        "agent_output": agent_trace,
        "llm_output": llm_result,
        "llm_result": llm_result,
        "guardrail_result": guardrail_result,
        "escalation_ticket": escalation_ticket,
        "memory": memory,
        "memory_layers": memory_layers(memory, conversation_id, customer_id, current_state),
        "latency": {key: round(value, 3) for key, value in latency.items()},
    }


def _retrieve_policies_if_enabled(
    user_message: str,
    current_state: str,
    intent: str,
    risk_result: dict,
    query_fn: Callable[..., list[dict]] | None = None,
) -> dict:
    if not is_rag_enabled():
        return {
            "success": False,
            "enabled": False,
            "backend": "bm25",
            "query": "",
            "retrieved_chunks": [],
            "fallback_reason": "rag_disabled",
        }
    return retrieve_policy_chunks(
        user_message=user_message,
        current_state=current_state,
        intent=intent,
        risk_result=risk_result,
        query_fn=query_fn,
    )


def _elapsed_ms(started_at: float) -> float:
    return max(0.0, (perf_counter() - started_at) * 1000)


def _timed_tool_call(latency: dict, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    started_at = perf_counter()
    try:
        return fn(*args, **kwargs)
    finally:
        latency["tool_call_ms"] += _elapsed_ms(started_at)
