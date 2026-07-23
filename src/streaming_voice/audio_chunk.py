"""Audio chunk primitives for streaming STT experiments."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass(frozen=True)
class StreamingAudioChunk:
    sequence_id: int
    audio_bytes: bytes
    mime_type: str = "audio/wav"
    duration_ms: int = 0
    received_at: str = field(default_factory=_utc_now)

    @property
    def byte_count(self) -> int:
        return len(self.audio_bytes)

    def snapshot(self) -> dict:
        return {
            "sequence_id": self.sequence_id,
            "byte_count": self.byte_count,
            "mime_type": self.mime_type,
            "duration_ms": self.duration_ms,
            "received_at": self.received_at,
        }
