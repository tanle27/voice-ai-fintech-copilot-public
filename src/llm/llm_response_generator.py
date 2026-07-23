"""Optional LLM-backed response generation with template fallback."""

from __future__ import annotations

import json
from typing import Any

from src.llm.client import OpenAILLMClient, is_llm_enabled
from src.llm.prompts import LLM_RESPONSE_SCHEMA, build_llm_context, build_llm_messages


class LLMResponseValidationError(ValueError):
    """Raised when an LLM response does not match the expected local contract."""


def generate_llm_response(
    *,
    user_message: str,
    current_state: str,
    intent: str,
    tool_results: dict,
    risk_result: dict,
    nba_result: dict,
    memory: dict | None,
    template_response: str,
    retrieved_policies: dict | None = None,
    agent_output: dict | None = None,
    llm_client: Any | None = None,
) -> dict:
    if not is_llm_enabled():
        return _fallback_result(template_response, "llm_disabled", enabled=False)

    try:
        context = build_llm_context(
            user_message=user_message,
            current_state=current_state,
            intent=intent,
            tool_results=tool_results,
            risk_result=risk_result,
            nba_result=nba_result,
            memory=memory,
            template_response=template_response,
            retrieved_policies=retrieved_policies,
            agent_output=agent_output,
        )
        system_prompt, user_prompt = build_llm_messages(context)
        client = llm_client or OpenAILLMClient()
        raw_response = client.generate_json(system_prompt, user_prompt, LLM_RESPONSE_SCHEMA)
        payload = _parse_llm_payload(raw_response, risk_result, context.get("available_policy_ids", []))
        return {
            "success": True,
            "enabled": True,
            "used_llm": True,
            "fallback_used": False,
            "fallback_reason": None,
            "assistant_response": payload["assistant_response"],
            "grounding_notes": payload["grounding_notes"],
            "used_policy_ids": payload["used_policy_ids"],
            "risk_acknowledged": payload["risk_acknowledged"],
        }
    except Exception as exc:
        return _fallback_result(template_response, str(exc), enabled=True)


def _parse_llm_payload(raw_response: str, risk_result: dict, available_policy_ids: list[str]) -> dict:
    payload = json.loads(raw_response)
    if not isinstance(payload, dict):
        raise LLMResponseValidationError("LLM response was not a JSON object.")

    assistant_response = payload.get("assistant_response")
    grounding_notes = payload.get("grounding_notes")
    used_policy_ids = payload.get("used_policy_ids")
    risk_acknowledged = payload.get("risk_acknowledged")

    if not isinstance(assistant_response, str) or not assistant_response.strip():
        raise LLMResponseValidationError("LLM response did not include assistant_response.")
    if not isinstance(grounding_notes, str):
        raise LLMResponseValidationError("LLM response did not include grounding_notes.")
    if not isinstance(used_policy_ids, list) or not all(isinstance(item, str) for item in used_policy_ids):
        raise LLMResponseValidationError("LLM response did not include used_policy_ids as strings.")
    if not isinstance(risk_acknowledged, bool):
        raise LLMResponseValidationError("LLM response did not include risk_acknowledged.")
    if risk_result.get("risk_detected") and not risk_acknowledged:
        raise LLMResponseValidationError("LLM response failed to acknowledge risk context.")
    unknown_policy_ids = sorted(set(used_policy_ids) - set(available_policy_ids))
    if unknown_policy_ids:
        raise LLMResponseValidationError(f"LLM response used unavailable policy IDs: {unknown_policy_ids}")

    return {
        "assistant_response": assistant_response.strip(),
        "grounding_notes": grounding_notes.strip(),
        "used_policy_ids": used_policy_ids,
        "risk_acknowledged": risk_acknowledged,
    }


def _fallback_result(template_response: str, reason: str, enabled: bool) -> dict:
    return {
        "success": False,
        "enabled": enabled,
        "used_llm": False,
        "fallback_used": True,
        "fallback_reason": reason,
        "assistant_response": template_response,
        "grounding_notes": "Template response used as fallback.",
        "used_policy_ids": [],
        "risk_acknowledged": False,
    }
