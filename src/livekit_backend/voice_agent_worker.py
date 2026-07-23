"""LiveKit voice-agent worker facade for synthetic fintech demos.

The concrete LiveKit SDK integration can sit behind ``VoiceRoomClientProtocol``.
Keeping the worker on a protocol boundary lets tests validate the room-agent
loop without requiring a running LiveKit server or browser audio stack.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Any, Callable, Protocol

from src.livekit_backend.contracts import CopilotTurnResponse, PUBLIC_DEMO_DISCLAIMERS
from src.livekit_backend.copilot_adapter import FintechCopilotLiveKitAdapter
from src.livekit_backend.sessions import DemoSession
from src.voice.tts import synthesize_speech


DEFAULT_VOICE_AGENT_LOG_PATH = Path("data/outputs/livekit_voice_agent_events.jsonl")
DEFAULT_AGENT_IDENTITY = "fintech-copilot-agent"


class VoiceRoomClientProtocol(Protocol):
    """Minimal room API required by the worker."""

    supports_barge_in: bool

    def join(self, *, room_name: str, participant_identity: str) -> dict:
        """Join a LiveKit room as the agent participant."""

    def speak_audio(self, *, audio_bytes: bytes, mime_type: str, metadata: dict[str, Any]) -> dict:
        """Publish or play assistant speech audio in the room."""

    def stop_speaking(self, *, reason: str) -> dict:
        """Stop assistant speech playback when interruption is supported."""


@dataclass(frozen=True)
class SpeechTranscriptEvent:
    """Transcript event received from the room or STT provider."""

    text: str
    is_final: bool = True
    participant_identity: str = "demo_participant"
    language: str = "vi"
    confidence: float | None = None
    interruption_detected: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class VoiceAgentTurnLatency:
    orchestrator_ms: float = 0.0
    tts_ms: float = 0.0
    speak_ms: float = 0.0
    total_ms: float = 0.0
    interruption_detected_ms: float | None = None
    playback_stop_ms: float | None = None

    def to_dict(self) -> dict[str, float | None]:
        return {
            "orchestrator_ms": round(self.orchestrator_ms, 4),
            "tts_ms": round(self.tts_ms, 4),
            "speak_ms": round(self.speak_ms, 4),
            "total_ms": round(self.total_ms, 4),
            "interruption_detected_ms": (
                round(self.interruption_detected_ms, 4) if self.interruption_detected_ms is not None else None
            ),
            "playback_stop_ms": round(self.playback_stop_ms, 4) if self.playback_stop_ms is not None else None,
        }


class JsonlVoiceAgentLogger:
    """Append-only JSONL audit log for LiveKit voice-agent events."""

    def __init__(self, log_path: Path | str = DEFAULT_VOICE_AGENT_LOG_PATH) -> None:
        self.log_path = Path(log_path)

    def log(self, record: dict[str, Any]) -> None:
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")


class LiveKitVoiceAgentWorker:
    """Thin worker that bridges LiveKit room events to the governed copilot."""

    def __init__(
        self,
        *,
        session: DemoSession,
        room_client: VoiceRoomClientProtocol,
        copilot_adapter: FintechCopilotLiveKitAdapter | None = None,
        tts_client: Any | None = None,
        tts_fn: Callable[..., dict] = synthesize_speech,
        logger: JsonlVoiceAgentLogger | None = None,
        participant_identity: str = DEFAULT_AGENT_IDENTITY,
    ) -> None:
        self.session = session
        self.room_client = room_client
        self.copilot_adapter = copilot_adapter or FintechCopilotLiveKitAdapter()
        self.tts_client = tts_client
        self.tts_fn = tts_fn
        self.logger = logger or JsonlVoiceAgentLogger()
        self.participant_identity = participant_identity

    def join_room(self) -> dict[str, Any]:
        self._assert_synthetic_session()
        join_result = self.room_client.join(
            room_name=self.session.room_name,
            participant_identity=self.participant_identity,
        )
        record = self._base_log_record("voice_agent_joined")
        record.update({"join_result": join_result})
        self.logger.log(record)
        return {
            "success": bool(join_result.get("success", True)),
            "room_name": self.session.room_name,
            "participant_identity": self.participant_identity,
            "synthetic_demo": True,
            "join_result": join_result,
        }

    def handle_transcript_event(self, event: SpeechTranscriptEvent) -> dict[str, Any]:
        """Process a transcript event and speak the assistant response for final text."""

        self._assert_synthetic_session()
        turn_started = perf_counter()
        barge_in_result = None
        latency = VoiceAgentTurnLatency()
        if event.interruption_detected:
            interrupt_started = perf_counter()
            barge_in_result = self.handle_interruption(reason="user_speech_detected")
            latency.interruption_detected_ms = _elapsed_ms(interrupt_started)
            latency.playback_stop_ms = barge_in_result.get("playback_stop_ms")

        cleaned_text = str(event.text or "").strip()
        if not event.is_final:
            result = {
                "success": True,
                "status": "waiting_for_final_transcript",
                "transcript": cleaned_text,
                "language": event.language,
                "barge_in_result": barge_in_result,
                "synthetic_demo": True,
            }
            self._log_transcript_event(event, result, event_type="voice_agent_partial_transcript")
            return result
        if not cleaned_text:
            result = {
                "success": False,
                "status": "empty_transcript",
                "error": "Final transcript text is required.",
                "synthetic_demo": True,
            }
            self._log_transcript_event(event, result, event_type="voice_agent_error")
            return result

        orchestrator_started = perf_counter()
        copilot_response = self.copilot_adapter.handle_text_turn(session=self.session, user_message=cleaned_text)
        latency.orchestrator_ms = _elapsed_ms(orchestrator_started)

        tts_started = perf_counter()
        tts_result = self.tts_fn(copilot_response.assistant_response, client=self.tts_client)
        latency.tts_ms = _elapsed_ms(tts_started)
        if not tts_result.get("success"):
            latency.total_ms = _elapsed_ms(turn_started)
            result = self._build_turn_result(
                status="tts_failed",
                event=event,
                copilot_response=copilot_response,
                tts_result=tts_result,
                speak_result={},
                latency=latency,
                barge_in_result=barge_in_result,
            )
            self._log_turn(event, result)
            return result

        audio_bytes = tts_result.get("audio_bytes") or b""
        response_format = tts_result.get("response_format") or "mp3"
        speak_started = perf_counter()
        speak_result = self.room_client.speak_audio(
            audio_bytes=audio_bytes,
            mime_type=f"audio/{response_format}",
            metadata={
                "session_id": self.session.session_id,
                "customer_id": self.session.customer_id,
                "scenario_id": self.session.scenario_id,
                "synthetic_demo": True,
            },
        )
        latency.speak_ms = _elapsed_ms(speak_started)
        latency.total_ms = _elapsed_ms(turn_started)

        result = self._build_turn_result(
            status="completed",
            event=event,
            copilot_response=copilot_response,
            tts_result=tts_result,
            speak_result=speak_result,
            latency=latency,
            barge_in_result=barge_in_result,
        )
        self._log_turn(event, result)
        return result

    def handle_interruption(self, *, reason: str = "manual_interrupt") -> dict[str, Any]:
        """Stop assistant playback if the room provider supports barge-in."""

        self._assert_synthetic_session()
        if not bool(getattr(self.room_client, "supports_barge_in", False)):
            result = {
                "success": False,
                "supported": False,
                "status": "barge_in_not_supported",
                "reason": reason,
            }
            record = self._base_log_record("voice_agent_interruption")
            record.update({"barge_in_result": result})
            self.logger.log(record)
            return result

        stop_started = perf_counter()
        stop_result = self.room_client.stop_speaking(reason=reason)
        result = {
            "success": bool(stop_result.get("success", True)),
            "supported": True,
            "status": "assistant_playback_stopped",
            "reason": reason,
            "playback_stop_ms": _elapsed_ms(stop_started),
            "provider_result": stop_result,
        }
        record = self._base_log_record("voice_agent_interruption")
        record.update({"barge_in_result": result})
        self.logger.log(record)
        return result

    def _build_turn_result(
        self,
        *,
        status: str,
        event: SpeechTranscriptEvent,
        copilot_response: CopilotTurnResponse,
        tts_result: dict[str, Any],
        speak_result: dict[str, Any],
        latency: VoiceAgentTurnLatency,
        barge_in_result: dict[str, Any] | None,
    ) -> dict[str, Any]:
        sanitized_tts = {key: value for key, value in tts_result.items() if key != "audio_bytes"}
        return {
            "success": status == "completed",
            "status": status,
            "session_id": self.session.session_id,
            "room_name": self.session.room_name,
            "customer_id": self.session.customer_id,
            "scenario_id": self.session.scenario_id,
            "scenario_name": self.session.scenario_name,
            "transcript": event.text.strip(),
            "language": event.language,
            "assistant_response": copilot_response.assistant_response,
            "intent": copilot_response.intent,
            "previous_state": copilot_response.previous_state,
            "current_state": copilot_response.current_state,
            "risk_level": copilot_response.risk_level,
            "escalated": copilot_response.escalated,
            "guardrail_passed": copilot_response.guardrail_passed,
            "tool_calls": list(copilot_response.trace.get("tool_calls") or []),
            "selected_agent": copilot_response.trace.get("selected_agent"),
            "barge_in_result": barge_in_result,
            "latency": latency.to_dict(),
            "tts_result": sanitized_tts,
            "speak_result": speak_result,
            "trace": copilot_response.trace,
            "synthetic_demo": True,
            "disclaimers": list(PUBLIC_DEMO_DISCLAIMERS),
        }

    def _log_turn(self, event: SpeechTranscriptEvent, result: dict[str, Any]) -> None:
        trace = result.get("trace") or {}
        record = self._base_log_record("voice_agent_turn")
        record.update(
            {
                "participant_identity": event.participant_identity,
                "language": event.language,
                "latency": result.get("latency"),
                "status": result.get("status"),
                "intent": result.get("intent"),
                "previous_state": result.get("previous_state"),
                "current_state": result.get("current_state"),
                "tool_calls": result.get("tool_calls") or [],
                "selected_agent": result.get("selected_agent"),
                "guardrails": trace.get("guardrail_result") or {},
                "risk_result": trace.get("risk_result") or {},
                "escalation": {
                    "escalated": result.get("escalated"),
                    "ticket": trace.get("escalation_ticket"),
                },
                "barge_in_result": result.get("barge_in_result"),
                "tts": result.get("tts_result"),
                "speak_result": result.get("speak_result"),
            }
        )
        self.logger.log(record)

    def _log_transcript_event(self, event: SpeechTranscriptEvent, result: dict[str, Any], *, event_type: str) -> None:
        record = self._base_log_record(event_type)
        record.update(
            {
                "participant_identity": event.participant_identity,
                "language": event.language,
                "is_final": event.is_final,
                "status": result.get("status"),
                "error": result.get("error"),
            }
        )
        self.logger.log(record)

    def _base_log_record(self, event_type: str) -> dict[str, Any]:
        return {
            "event_type": event_type,
            "created_at": _utc_now(),
            "session_id": self.session.session_id,
            "room_name": self.session.room_name,
            "selected_customer": self.session.customer_id,
            "scenario_id": self.session.scenario_id,
            "scenario_name": self.session.scenario_name,
            "synthetic_demo": True,
        }

    def _assert_synthetic_session(self) -> None:
        if not self.session.session_id.startswith("LKS_"):
            raise ValueError("LiveKit voice agent only accepts synthetic demo sessions.")
        if not self.session.room_name.startswith("demo-"):
            raise ValueError("LiveKit voice agent only joins synthetic demo rooms.")
        if not self.session.customer_id.startswith("CUST_"):
            raise ValueError("LiveKit voice agent only accepts synthetic customer IDs.")


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _elapsed_ms(start: float) -> float:
    return (perf_counter() - start) * 1000
