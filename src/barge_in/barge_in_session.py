"""Session wrapper for v1.4 barge-in state."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from time import perf_counter
from uuid import uuid4

from src.barge_in.playback_controller import PlaybackController
from src.streaming_voice.stream_session import StreamingVoiceSession


USER_LISTENING = "listening"
USER_PARTIAL_TRANSCRIPT = "partial_transcript"
USER_FINAL_TRANSCRIPT = "final_transcript"
USER_INPUT_STATES = {USER_LISTENING, USER_PARTIAL_TRANSCRIPT, USER_FINAL_TRANSCRIPT}

BARGE_IN_LATENCY_FIELDS = (
    "interruption_detected_ms",
    "playback_stop_ms",
    "recovery_to_listening_ms",
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass
class BargeInSession:
    streaming_session: StreamingVoiceSession
    session_id: str = field(default_factory=lambda: f"BIV_{uuid4().hex[:8].upper()}")
    playback: PlaybackController = field(default_factory=PlaybackController)
    user_input_state: str = USER_LISTENING
    interrupted_response: dict | None = None
    interruption_events: list[dict] = field(default_factory=list)
    latency: dict[str, float] = field(
        default_factory=lambda: {field_name: 0.0 for field_name in BARGE_IN_LATENCY_FIELDS}
    )
    created_at: str = field(default_factory=_utc_now)
    updated_at: str = field(default_factory=_utc_now)
    _started_at: float = field(default_factory=perf_counter, repr=False)

    @property
    def conversation_id(self) -> str:
        return self.streaming_session.conversation_id

    @property
    def customer_id(self) -> str:
        return self.streaming_session.customer_id

    @property
    def memory(self) -> dict | None:
        return self.streaming_session.memory

    def set_user_input_state(self, state: str) -> None:
        if state not in USER_INPUT_STATES:
            raise ValueError(f"Unsupported user input state: {state}")
        self.user_input_state = state
        self.updated_at = _utc_now()

    def start_assistant_playback(
        self,
        *,
        response_text: str,
        audio_path: str | None = None,
        source_trace: dict | None = None,
    ) -> dict:
        self.playback.start(response_text=response_text, audio_path=audio_path)
        self.interrupted_response = {
            "response_text": response_text,
            "audio_path": audio_path,
            "interrupted": False,
            "interruption_reason": "",
            "source_trace": source_trace or {},
        }
        self.updated_at = _utc_now()
        return self.playback.snapshot()

    def mark_interrupted(self, detection: dict) -> dict:
        self.record_latency("interruption_detected_ms", self.elapsed_ms())
        playback_snapshot = self.playback.stop(reason="interrupted")
        self.record_latency("playback_stop_ms", self.elapsed_ms())
        if self.interrupted_response is None:
            self.interrupted_response = {}
        self.interrupted_response.update(
            {
                "interrupted": True,
                "interruption_reason": detection.get("reason", "interrupted"),
                "playback_state": playback_snapshot,
            }
        )
        event = {
            "detection": detection,
            "playback": playback_snapshot,
            "interrupted_response": self.interrupted_response,
            "created_at": _utc_now(),
        }
        self.interruption_events.append(event)
        self.start_listening_for_new_input()
        self.updated_at = _utc_now()
        return event

    def start_listening_for_new_input(self) -> None:
        self.user_input_state = USER_LISTENING
        self.record_latency("recovery_to_listening_ms", self.elapsed_ms())
        self.updated_at = _utc_now()

    def mark_partial_transcript(self) -> None:
        self.set_user_input_state(USER_PARTIAL_TRANSCRIPT)

    def mark_final_transcript(self) -> None:
        self.set_user_input_state(USER_FINAL_TRANSCRIPT)

    def elapsed_ms(self) -> float:
        return round((perf_counter() - self._started_at) * 1000, 3)

    def record_latency(self, field_name: str, elapsed_ms: float) -> None:
        if field_name not in BARGE_IN_LATENCY_FIELDS:
            raise ValueError(f"Unsupported barge-in latency field: {field_name}")
        self.latency[field_name] = round(max(0.0, float(elapsed_ms)), 3)

    def latency_snapshot(self) -> dict:
        return {field_name: round(float(self.latency.get(field_name, 0.0)), 3) for field_name in BARGE_IN_LATENCY_FIELDS}

    def snapshot(self) -> dict:
        return {
            "session_id": self.session_id,
            "conversation_id": self.conversation_id,
            "customer_id": self.customer_id,
            "user_input_state": self.user_input_state,
            "playback": self.playback.snapshot(),
            "interrupted_response": self.interrupted_response or {},
            "interruption_events": self.interruption_events,
            "latency": self.latency_snapshot(),
            "streaming_session": self.streaming_session.snapshot(),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
