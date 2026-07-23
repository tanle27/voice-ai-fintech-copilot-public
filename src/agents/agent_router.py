"""Feature-flagged advisory agent router."""

from __future__ import annotations

import os

from src.agents.base_agent import AgentContext, safe_agent_run
from src.agents.collections_agent import CollectionsAgent
from src.agents.compliance_agent import ComplianceAgent
from src.agents.sales_agent import SalesAgent
from src.agents.summary_agent import SummaryAgent
from src.agents.supervisor_agent import SupervisorAgent


AGENT_ENABLED_VALUES = {"1", "true", "yes", "on"}


def is_agents_enabled(value: str | None = None) -> bool:
    raw_value = os.getenv("USE_AGENTS", "false") if value is None else value
    return str(raw_value).strip().lower() in AGENT_ENABLED_VALUES


def run_agent_layer(context: AgentContext) -> dict:
    if not is_agents_enabled():
        return disabled_agent_trace()

    planning_result = run_agent_planning(context)
    compliance_result = run_compliance_agent(
        AgentContext(
            conversation_id=context.conversation_id,
            customer_id=context.customer_id,
            user_message=context.user_message,
            previous_state=context.previous_state,
            current_state=context.current_state,
            intent_result=context.intent_result,
            use_case=context.use_case,
            tool_results=context.tool_results,
            risk_result=context.risk_result,
            nba_result=context.nba_result,
            memory=context.memory,
            retrieved_policies=context.retrieved_policies,
            response_plan=planning_result.get("agent_response_plan") or {},
            final_response=context.final_response,
        )
    )
    agent_outputs = list(planning_result.get("agent_outputs") or [])
    if compliance_result.get("enabled"):
        agent_outputs.append(compliance_result)

    return {
        "success": all(output.get("status") == "success" for output in agent_outputs),
        "enabled": True,
        "route": [output.get("agent") for output in agent_outputs],
        "agent_outputs": agent_outputs,
        "final_recommendation": _final_recommendation(agent_outputs),
        "selected_agent": planning_result.get("selected_agent"),
        "agent_route_reason": planning_result.get("agent_route_reason"),
        "agent_response_plan": planning_result.get("agent_response_plan") or {},
        "compliance_agent_result": compliance_result,
    }


def disabled_agent_trace() -> dict:
    return {
        "success": False,
        "enabled": False,
        "route": [],
        "agent_outputs": [],
        "selected_agent": None,
        "agent_route_reason": "agents_disabled",
        "agent_response_plan": {},
        "compliance_agent_result": {
            "agent": "compliance",
            "status": "skipped",
            "enabled": False,
            "reason": "agents_disabled",
        },
        "fallback_reason": "agents_disabled",
    }


def run_agent_planning(context: AgentContext) -> dict:
    if not is_agents_enabled():
        return disabled_agent_trace()

    supervisor_result = safe_agent_run(SupervisorAgent(), context)
    specialist_name = supervisor_result.get("specialist", "compliance")
    specialist = _specialist_agent(specialist_name)

    agent_outputs = [supervisor_result]
    specialist_result = {}
    if specialist is not None:
        specialist_result = safe_agent_run(specialist, context)
        agent_outputs.append(specialist_result)

    response_plan = specialist_result.get("response_plan") or _default_response_plan(specialist_name, context)
    return {
        "success": all(output.get("status") == "success" for output in agent_outputs),
        "enabled": True,
        "route": [output.get("agent") for output in agent_outputs],
        "agent_outputs": agent_outputs,
        "selected_agent": specialist_name,
        "agent_route_reason": supervisor_result.get("handoff_reason", ""),
        "agent_response_plan": response_plan,
    }


def run_compliance_agent(context: AgentContext) -> dict:
    if not is_agents_enabled():
        return disabled_agent_trace()["compliance_agent_result"]
    return {
        **safe_agent_run(ComplianceAgent(), context),
        "enabled": True,
    }


def _specialist_agent(name: str):
    if name == "sales":
        return SalesAgent()
    if name == "collections":
        return CollectionsAgent()
    if name == "summary":
        return SummaryAgent()
    if name == "compliance":
        return None
    return None


def _final_recommendation(agent_outputs: list[dict]) -> str:
    for output in agent_outputs:
        if output.get("status") != "success":
            return "use_template_fallback"
    compliance = next((output for output in agent_outputs if output.get("agent") == "compliance"), {})
    return compliance.get("recommended_action", "continue_with_guardrails")


def _default_response_plan(specialist_name: str, context: AgentContext) -> dict:
    return {
        "use_case": specialist_name or context.use_case,
        "objective": "Use deterministic state, approved tool outputs, policy, and guardrails for the final response.",
        "allowed_claims": [],
        "blocked_claims": [
            "Do not invent financial facts.",
            "Do not change state from the agent layer.",
            "Do not call tools from the agent layer.",
        ],
        "required_sources": ["state_machine", "tool_results", "risk_result", "policy"],
        "policy_ids": [],
    }
