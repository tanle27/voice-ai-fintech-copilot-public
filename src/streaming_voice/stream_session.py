"""Session state for v1.3 streaming STT turns."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from time import perf_counter
from uuid import uuid4

from src.conversation import states
from src.streaming_voice.audio_chunk import StreamingAudioChunk
from src.streaming_voice.partial_transcript import PartialTranscriptBuffer


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


STREAMING_LATENCY_FIELDS = (
    "first_partial_transcript_ms",
    "final_transcript_ms",
    "agent_ms",
    "tts_ms",
    "total_ms",
)


@dataclass
class StreamingVoiceSession:
    conversation_id: str
    customer_id: str
    current_state: str = states.START
    conversation_history: list[dict] = field(default_factory=list)
    memory: dict | None = None
    session_id: str = field(default_factory=lambda: f"STV_{uuid4().hex[:8].upper()}")
    status: str = "idle"
    chunks: list[StreamingAudioChunk] = field(default_factory=list)
    transcript_buffer: PartialTranscriptBuffer = field(default_factory=PartialTranscriptBuffer)
    manual_stop_requested: bool = False
    latest_result: dict | None = None
    latest_transcript: str = ""
    latest_response: str = ""
    latency: dict[str, float] = field(
        default_factory=lambda: {field_name: 0.0 for field_name in STREAMING_LATENCY_FIELDS}
    )
    created_at: str = field(default_factory=_utc_now)
    updated_at: str = field(default_factory=_utc_now)
    _started_at: float = field(default_factory=perf_counter, repr=False)

    def start(self) -> None:
        if self.status == "idle":
            self._started_at = perf_counter()
        self.status = "streaming"
        self.updated_at = _utc_now()

    def add_audio_chunk(
        self,
        audio_bytes: bytes,
        *,
        mime_type: str = "audio/wav",
        duration_ms: int = 0,
    ) -> StreamingAudioChunk:
        if not audio_bytes:
            raise ValueError("audio_bytes is required.")
        if self.status == "idle":
            self.start()
        chunk = StreamingAudioChunk(
            sequence_id=len(self.chunks) + 1,
            audio_bytes=audio_bytes,
            mime_type=mime_type,
            duration_ms=max(0, int(duration_ms or 0)),
        )
        self.chunks.append(chunk)
        self.updated_at = _utc_now()
        return chunk

    def add_partial_transcript(
        self,
        text: str,
        *,
        confidence: float | None = None,
    ) -> dict:
        elapsed_ms = self.elapsed_ms()
        event = self.transcript_buffer.add_partial(
            text,
            confidence=confidence,
            latency_ms=elapsed_ms,
        )
        if self.latency["first_partial_transcript_ms"] == 0.0 and event.text:
            self.latency["first_partial_transcript_ms"] = round(elapsed_ms, 3)
        self.updated_at = _utc_now()
        return event.snapshot()

    def confirm_final_transcript(
        self,
        text: str | None = None,
        *,
        confidence: float | None = None,
    ) -> dict:
        elapsed_ms = self.elapsed_ms()
        event = self.transcript_buffer.confirm_final(
            text,
            confidence=confidence,
            latency_ms=elapsed_ms,
        )
        self.latency["final_transcript_ms"] = round(elapsed_ms, 3)
        self.latest_transcript = event.text
        self.status = "finalized"
        self.updated_at = _utc_now()
        return event.snapshot()

    def request_manual_stop(self) -> None:
        self.manual_stop_requested = True
        self.status = "finalizing"
        self.updated_at = _utc_now()

    def combined_audio(self) -> bytes:
        return b"".join(chunk.audio_bytes for chunk in self.chunks)

    def chunk_count(self) -> int:
        return len(self.chunks)

    def has_audio(self) -> bool:
        return bool(self.chunks)

    def elapsed_ms(self) -> float:
        return round((perf_counter() - self._started_at) * 1000, 3)

    def record_latency(self, field_name: str, elapsed_ms: float) -> None:
        if field_name not in STREAMING_LATENCY_FIELDS:
            raise ValueError(f"Unsupported streaming latency field: {field_name}")
        self.latency[field_name] = round(max(0.0, float(elapsed_ms)), 3)

    def finish_latency(self) -> dict:
        self.record_latency("total_ms", self.elapsed_ms())
        return self.latency_snapshot()

    def apply_turn_result(self, result: dict) -> None:
        self.latest_result = result
        self.latest_transcript = str(result.get("transcript") or self.latest_transcript)
        self.latest_response = str(result.get("assistant_response") or result.get("text_response") or "")
        self.current_state = str(result.get("current_state") or self.current_state)
        if result.get("memory") is not None:
            self.memory = result["memory"]
        if result.get("success"):
            self.conversation_history.extend(
                [
                    {"role": "user", "content": self.latest_transcript},
                    {"role": "assistant", "content": self.latest_response},
                ]
            )
        self.status = "completed" if result.get("success") else "failed"
        self.updated_at = _utc_now()

    def latency_snapshot(self) -> dict:
        return {field_name: round(float(self.latency.get(field_name, 0.0)), 3) for field_name in STREAMING_LATENCY_FIELDS}

    def snapshot(self) -> dict:
        return {
            "session_id": self.session_id,
            "conversation_id": self.conversation_id,
            "customer_id": self.customer_id,
            "current_state": self.current_state,
            "status": self.status,
            "chunk_count": self.chunk_count(),
            "manual_stop_requested": self.manual_stop_requested,
            "latest_transcript": self.latest_transcript,
            "latest_response": self.latest_response,
            "latency": self.latency_snapshot(),
            "transcript_buffer": self.transcript_buffer.snapshot(),
            "chunks": [chunk.snapshot() for chunk in self.chunks],
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
