"""Small audio chunk buffer for the v1.2 near-real-time voice prototype."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(frozen=True)
class AudioChunk:
    sequence_id: int
    audio_bytes: bytes
    mime_type: str = "audio/wav"
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    )

    @property
    def byte_count(self) -> int:
        return len(self.audio_bytes)


@dataclass
class ChunkBuffer:
    """Collect short audio chunks until a turn is finalized."""

    chunks: list[AudioChunk] = field(default_factory=list)

    def add_chunk(self, audio_bytes: bytes, mime_type: str = "audio/wav") -> AudioChunk:
        if not audio_bytes:
            raise ValueError("audio_bytes is required.")
        chunk = AudioChunk(
            sequence_id=len(self.chunks) + 1,
            audio_bytes=audio_bytes,
            mime_type=mime_type,
        )
        self.chunks.append(chunk)
        return chunk

    def clear(self) -> None:
        self.chunks.clear()

    def has_audio(self) -> bool:
        return bool(self.chunks)

    def combined_audio(self) -> bytes:
        return b"".join(chunk.audio_bytes for chunk in self.chunks)

    def byte_count(self) -> int:
        return sum(chunk.byte_count for chunk in self.chunks)

    def chunk_count(self) -> int:
        return len(self.chunks)

    def latest_mime_type(self) -> str:
        if not self.chunks:
            return "audio/wav"
        return self.chunks[-1].mime_type

    def snapshot(self) -> dict:
        return {
            "chunk_count": self.chunk_count(),
            "byte_count": self.byte_count(),
            "latest_mime_type": self.latest_mime_type(),
            "chunks": [
                {
                    "sequence_id": chunk.sequence_id,
                    "byte_count": chunk.byte_count,
                    "mime_type": chunk.mime_type,
                    "created_at": chunk.created_at,
                }
                for chunk in self.chunks
            ],
        }
