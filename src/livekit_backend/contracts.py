"""Pydantic contracts for the v1.5 LiveKit demo backend."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


PUBLIC_DEMO_DISCLAIMERS = [
    "Synthetic demo only. No real customer data is used.",
    "No real banking, lending, repayment, or collections action is performed.",
    "This demo does not provide financial or legal advice.",
    "Human escalation is simulated for product evaluation.",
]


class DemoSessionCreateRequest(BaseModel):
    customer_id: str | None = Field(default=None, description="Synthetic customer ID.")
    scenario_id: str | None = Field(default=None, description="Synthetic scenario ID.")
    participant_label: str | None = Field(default=None, description="Optional demo participant label.")


class DemoSessionResponse(BaseModel):
    success: bool = True
    session_id: str
    room_name: str
    customer_id: str
    scenario_id: str | None = None
    scenario_name: str | None = None
    opening_user_message: str | None = None
    initial_state: str
    participant_label: str
    synthetic_demo: bool = True
    disclaimers: list[str] = Field(default_factory=lambda: list(PUBLIC_DEMO_DISCLAIMERS))


class LiveKitTokenRequest(BaseModel):
    session_id: str
    participant_identity: str | None = None
    participant_name: str | None = None


class LiveKitTokenResponse(BaseModel):
    success: bool = True
    token: str
    url: str
    room_name: str
    participant_identity: str
    expires_in_seconds: int
    synthetic_demo: bool = True
    disclaimers: list[str] = Field(default_factory=lambda: list(PUBLIC_DEMO_DISCLAIMERS))


class CopilotTurnRequest(BaseModel):
    session_id: str
    user_message: str


class CopilotTurnResponse(BaseModel):
    success: bool = True
    session_id: str
    customer_id: str
    user_message: str
    assistant_response: str
    previous_state: str
    current_state: str
    intent: str
    risk_level: str
    escalated: bool
    guardrail_passed: bool
    assistant_audio_base64: str = ""
    assistant_audio_mime_type: str | None = None
    assistant_audio_path: str | None = None
    tts_provider: str | None = None
    tts_model: str | None = None
    tts_voice: str | None = None
    synthetic_demo: bool = True
    disclaimers: list[str] = Field(default_factory=lambda: list(PUBLIC_DEMO_DISCLAIMERS))
    trace: dict[str, Any]


class LiveKitVoiceTurnRequest(BaseModel):
    session_id: str
    audio_base64: str
    mime_type: str = "audio/webm"


class LiveKitVoiceTurnResponse(BaseModel):
    success: bool = True
    session_id: str
    transcript: str
    stt_provider: str
    stt_model: str
    language: str
    input_audio_path: str | None = None
    synthetic_demo: bool = True
    disclaimers: list[str] = Field(default_factory=lambda: list(PUBLIC_DEMO_DISCLAIMERS))


class DemoOptionsResponse(BaseModel):
    success: bool = True
    customers: list[dict[str, str]]
    scenarios: list[dict[str, str]]
    synthetic_demo: bool = True
    disclaimers: list[str] = Field(default_factory=lambda: list(PUBLIC_DEMO_DISCLAIMERS))
