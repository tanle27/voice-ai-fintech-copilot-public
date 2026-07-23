"""Streaming STT adapter interfaces for the v1.3 prototype."""

from __future__ import annotations

from typing import Any

from src.streaming_voice.audio_chunk import StreamingAudioChunk


class StreamingSTTClientError(RuntimeError):
    """Raised when streaming STT cannot produce transcript events."""


class SimulatedStreamingSTTClient:
    """Small deterministic adapter used for tests and local prototype wiring."""

    def __init__(self, partials: list[str] | None = None, final_text: str | None = None) -> None:
        self.partials = list(partials or [])
        self.final_text = final_text
        self._index = 0

    def transcribe_chunk(self, chunk: StreamingAudioChunk) -> dict:
        if self._index < len(self.partials):
            text = self.partials[self._index]
        else:
            text = self.final_text or ""
        self._index += 1
        return {
            "success": True,
            "event_type": "partial",
            "provider": "simulated",
            "model": "simulated-streaming-stt",
            "language": "vi",
            "text": text,
            "is_final": False,
            "confidence": None,
            "chunk_sequence_id": chunk.sequence_id,
        }

    def finalize(self) -> dict:
        final_text = self.final_text
        if final_text is None and self.partials:
            final_text = self.partials[-1]
        return {
            "success": True,
            "event_type": "final",
            "provider": "simulated",
            "model": "simulated-streaming-stt",
            "language": "vi",
            "text": str(final_text or "").strip(),
            "is_final": True,
            "confidence": None,
        }


def transcribe_stream_chunk(chunk: StreamingAudioChunk, client: Any) -> dict:
    if client is None or not hasattr(client, "transcribe_chunk"):
        return {
            "success": False,
            "error_code": "STREAMING_STT_CLIENT_REQUIRED",
            "message": "A streaming STT client with transcribe_chunk() is required.",
        }
    try:
        return client.transcribe_chunk(chunk)
    except Exception as exc:
        return {
            "success": False,
            "error_code": "STREAMING_STT_FAILED",
            "message": str(exc),
        }


def finalize_stream_transcript(client: Any) -> dict:
    if client is None or not hasattr(client, "finalize"):
        return {
            "success": False,
            "error_code": "STREAMING_STT_FINALIZE_REQUIRED",
            "message": "A streaming STT client with finalize() is required.",
        }
    try:
        return client.finalize()
    except Exception as exc:
        return {
            "success": False,
            "error_code": "STREAMING_STT_FINALIZE_FAILED",
            "message": str(exc),
        }
