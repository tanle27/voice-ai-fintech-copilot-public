"""Session state for optional v1.6 streaming conversation."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import uuid4

from src.conversation import states
from src.conversation.memory import (
    clear_ephemeral_turn,
    create_memory,
    memory_layers,
    update_partial_transcript,
)
from src.streaming.partial_transcript import PartialTranscriptState
from src.streaming.stream_metrics import StreamingLatencyMetrics


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass(frozen=True)
class AudioChunk:
    sequence_id: int
    audio_bytes: bytes
    mime_type: str = "audio/wav"
    duration_ms: int = 0
    received_at: str = field(default_factory=_utc_now)

    def snapshot(self) -> dict:
        return {
            "sequence_id": self.sequence_id,
            "byte_count": len(self.audio_bytes),
            "mime_type": self.mime_type,
            "duration_ms": self.duration_ms,
            "received_at": self.received_at,
        }


@dataclass
class StreamingConversationSession:
    conversation_id: str
    customer_id: str
    current_state: str = states.START
    conversation_history: list[dict] = field(default_factory=list)
    memory: dict | None = None
    session_id: str = field(default_factory=lambda: f"SCV_{uuid4().hex[:8].upper()}")
    turn_id: str = field(default_factory=lambda: f"TURN_{uuid4().hex[:8].upper()}")
    status: str = "idle"
    audio_chunks: list[AudioChunk] = field(default_factory=list)
    transcript: PartialTranscriptState = field(default_factory=PartialTranscriptState)
    metrics: StreamingLatencyMetrics = field(default_factory=StreamingLatencyMetrics)
    manual_stop_requested: bool = False
    latest_trace: dict | None = None
    latest_assistant_response: str = ""
    latest_latency_result: dict | None = None
    latest_result: dict | None = None
    created_at: str = field(default_factory=_utc_now)
    updated_at: str = field(default_factory=_utc_now)

    def start_listening(self) -> None:
        if self.status in {"idle", "completed", "failed"}:
            self.metrics = StreamingLatencyMetrics()
            self.turn_id = f"TURN_{uuid4().hex[:8].upper()}"
            self.audio_chunks = []
            self.transcript = PartialTranscriptState()
            self.manual_stop_requested = False
        if self.memory is None:
            self.memory = create_memory(self.conversation_id, self.customer_id, self.current_state)
        self.status = "listening"
        self.updated_at = _utc_now()

    def receive_audio_chunk(
        self,
        audio_bytes: bytes,
        *,
        mime_type: str = "audio/wav",
        duration_ms: int = 0,
    ) -> AudioChunk:
        if not audio_bytes:
            raise ValueError("audio_bytes is required.")
        if self.status in {"idle", "completed", "failed"}:
            self.start_listening()
        chunk = AudioChunk(
            sequence_id=len(self.audio_chunks) + 1,
            audio_bytes=audio_bytes,
            mime_type=mime_type,
            duration_ms=max(0, int(duration_ms or 0)),
        )
        self.audio_chunks.append(chunk)
        self.metrics.mark_first_audio_chunk_if_needed()
        self.metrics.add_audio_capture_duration(chunk.duration_ms)
        self.updated_at = _utc_now()
        return chunk

    def update_partial_transcript(
        self,
        text: str,
        *,
        confidence: float | None = None,
    ) -> dict:
        event = self.transcript.update_partial(
            text,
            confidence=confidence,
            latency_ms=self.metrics.elapsed_ms(),
        )
        if event.text:
            self.metrics.mark_first_partial_if_needed()
            self.status = "partial_transcript"
            self.memory = update_partial_transcript(
                self.memory,
                event.text,
                conversation_id=self.conversation_id,
                customer_id=self.customer_id,
                current_state=self.current_state,
                active_stream_session_id=self.session_id,
                temporary_timing=self.metrics.snapshot(),
            )
        self.updated_at = _utc_now()
        return event.snapshot()

    def request_manual_stop(self) -> None:
        self.manual_stop_requested = True
        self.metrics.mark_speech_end()
        self.status = "finalizing"
        self.updated_at = _utc_now()

    def confirm_final_transcript(
        self,
        text: str | None = None,
        *,
        confidence: float | None = None,
    ) -> dict:
        self.metrics.mark_final_transcript()
        event = self.transcript.confirm_final(
            text,
            confidence=confidence,
            latency_ms=self.metrics.values["final_transcript_ms"],
        )
        self.status = "final_transcript"
        self.updated_at = _utc_now()
        return event.snapshot()

    def apply_copilot_trace(self, trace: dict, *, final_transcript: str) -> None:
        assistant_response = str(trace.get("assistant_response") or "")
        self.latest_trace = trace
        self.latest_assistant_response = assistant_response
        self.current_state = str(trace.get("current_state") or self.current_state)
        if trace.get("memory") is not None:
            self.memory = trace["memory"]
        self.conversation_history.extend(
            [
                {"role": "user", "content": final_transcript},
                {"role": "assistant", "content": assistant_response},
            ]
        )
        self.status = "completed"
        self.updated_at = _utc_now()

    def apply_result(self, result: dict) -> None:
        self.latest_result = result
        self.latest_latency_result = result.get("latency_result")
        self.updated_at = _utc_now()

    def clear_ephemeral_memory(self) -> None:
        self.memory = clear_ephemeral_turn(
            self.memory,
            conversation_id=self.conversation_id,
            customer_id=self.customer_id,
        )
        self.updated_at = _utc_now()

    def chunk_count(self) -> int:
        return len(self.audio_chunks)

    def combined_audio(self) -> bytes:
        return b"".join(chunk.audio_bytes for chunk in self.audio_chunks)

    def snapshot(self) -> dict:
        return {
            "session_id": self.session_id,
            "conversation_id": self.conversation_id,
            "turn_id": self.turn_id,
            "customer_id": self.customer_id,
            "current_state": self.current_state,
            "status": self.status,
            "chunk_count": self.chunk_count(),
            "manual_stop_requested": self.manual_stop_requested,
            "latest_assistant_response": self.latest_assistant_response,
            "latency": self.metrics.snapshot(),
            "latency_result": self.latest_latency_result,
            "memory_layers": memory_layers(
                self.memory,
                self.conversation_id,
                self.customer_id,
                self.current_state,
            ),
            "transcript": self.transcript.snapshot(),
            "chunks": [chunk.snapshot() for chunk in self.audio_chunks],
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
