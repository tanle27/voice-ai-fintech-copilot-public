"""Session state for the v1.2 near-real-time voice prototype."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import uuid4

from src.conversation import states
from src.realtime_voice.chunk_buffer import ChunkBuffer


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass
class RealtimeVoiceSession:
    conversation_id: str
    customer_id: str
    current_state: str = states.START
    conversation_history: list[dict] = field(default_factory=list)
    memory: dict | None = None
    session_id: str = field(default_factory=lambda: f"RTV_{uuid4().hex[:8].upper()}")
    status: str = "idle"
    chunk_buffer: ChunkBuffer = field(default_factory=ChunkBuffer)
    manual_stop_requested: bool = False
    interrupted: bool = False
    latest_transcript: str = ""
    latest_response: str = ""
    latest_result: dict | None = None
    created_at: str = field(default_factory=_utc_now)
    updated_at: str = field(default_factory=_utc_now)

    def start_capture(self) -> None:
        self.status = "capturing"
        self.manual_stop_requested = False
        self.updated_at = _utc_now()

    def add_audio_chunk(self, audio_bytes: bytes, mime_type: str = "audio/wav") -> dict:
        if self.status == "idle":
            self.start_capture()
        chunk = self.chunk_buffer.add_chunk(audio_bytes, mime_type=mime_type)
        self.updated_at = _utc_now()
        return {
            "sequence_id": chunk.sequence_id,
            "byte_count": chunk.byte_count,
            "mime_type": chunk.mime_type,
        }

    def request_manual_stop(self) -> None:
        self.manual_stop_requested = True
        self.status = "finalizing"
        self.updated_at = _utc_now()

    def mark_interrupted(self) -> None:
        self.interrupted = True
        self.status = "interrupted"
        self.updated_at = _utc_now()

    def reset_turn(self) -> None:
        self.chunk_buffer.clear()
        self.manual_stop_requested = False
        self.status = "idle"
        self.updated_at = _utc_now()

    def apply_turn_result(self, result: dict) -> None:
        self.latest_result = result
        self.latest_transcript = str(result.get("transcript") or "")
        self.latest_response = str(result.get("assistant_response") or result.get("text_response") or "")
        self.current_state = str(result.get("current_state") or self.current_state)
        if result.get("memory") is not None:
            self.memory = result["memory"]
        self.conversation_history.extend(
            [
                {"role": "user", "content": self.latest_transcript},
                {"role": "assistant", "content": self.latest_response},
            ]
        )
        self.status = "completed" if result.get("success") else "failed"
        self.updated_at = _utc_now()

    def snapshot(self) -> dict:
        return {
            "session_id": self.session_id,
            "conversation_id": self.conversation_id,
            "customer_id": self.customer_id,
            "current_state": self.current_state,
            "status": self.status,
            "manual_stop_requested": self.manual_stop_requested,
            "interrupted": self.interrupted,
            "latest_transcript": self.latest_transcript,
            "latest_response": self.latest_response,
            "chunk_buffer": self.chunk_buffer.snapshot(),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
