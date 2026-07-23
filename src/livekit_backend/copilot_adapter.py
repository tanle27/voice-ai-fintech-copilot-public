"""Adapter from LiveKit demo sessions into the existing governed copilot."""

from __future__ import annotations

from typing import Callable

from src.conversation.orchestrator import handle_user_message
from src.livekit_backend.contracts import CopilotTurnResponse, PUBLIC_DEMO_DISCLAIMERS
from src.livekit_backend.sessions import DemoSession


class FintechCopilotLiveKitAdapter:
    def __init__(self, copilot_fn: Callable[..., dict] = handle_user_message) -> None:
        self.copilot_fn = copilot_fn

    def handle_text_turn(self, *, session: DemoSession, user_message: str) -> CopilotTurnResponse:
        cleaned_message = str(user_message or "").strip()
        if not cleaned_message:
            raise ValueError("user_message is required.")

        trace = self.copilot_fn(
            conversation_id=session.session_id,
            customer_id=session.customer_id,
            user_message=cleaned_message,
            current_state=session.current_state,
            conversation_history=session.conversation_history,
            memory=session.memory,
        )
        assistant_response = trace.get("assistant_response", "")
        session.current_state = trace.get("current_state", session.current_state)
        session.memory = trace.get("memory")
        session.conversation_history.extend(
            [
                {"role": "user", "content": cleaned_message},
                {"role": "assistant", "content": assistant_response},
            ]
        )

        risk_result = trace.get("risk_result") or {}
        guardrail_result = trace.get("guardrail_result") or {}
        return CopilotTurnResponse(
            session_id=session.session_id,
            customer_id=session.customer_id,
            user_message=cleaned_message,
            assistant_response=assistant_response,
            previous_state=trace.get("previous_state", ""),
            current_state=trace.get("current_state", session.current_state),
            intent=(trace.get("intent_result") or {}).get("intent", "unknown"),
            risk_level=risk_result.get("risk_level", "low"),
            escalated=bool(trace.get("escalation_ticket")),
            guardrail_passed=bool(guardrail_result.get("passed", False)),
            disclaimers=list(PUBLIC_DEMO_DISCLAIMERS),
            trace=trace,
        )

