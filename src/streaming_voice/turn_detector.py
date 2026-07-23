"""Turn detection for streaming STT finalization."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class StreamingTurnDetectionResult:
    should_finalize: bool
    reason: str
    manual_stop: bool = False
    silence_ms: int = 0
    silence_threshold_ms: int = 0
    chunk_count: int = 0

    def snapshot(self) -> dict:
        return {
            "should_finalize": self.should_finalize,
            "reason": self.reason,
            "manual_stop": self.manual_stop,
            "silence_ms": self.silence_ms,
            "silence_threshold_ms": self.silence_threshold_ms,
            "chunk_count": self.chunk_count,
        }


@dataclass
class StreamingTurnDetector:
    silence_threshold_ms: int = 900
    enable_silence_detection: bool = False

    def evaluate(
        self,
        *,
        chunk_count: int,
        has_partial_transcript: bool = False,
        manual_stop: bool = False,
        silence_ms: int | None = None,
    ) -> StreamingTurnDetectionResult:
        observed_silence = max(0, int(silence_ms or 0))
        if chunk_count <= 0 and not has_partial_transcript:
            return StreamingTurnDetectionResult(
                should_finalize=False,
                reason="no_audio",
                manual_stop=manual_stop,
                silence_ms=observed_silence,
                silence_threshold_ms=self.silence_threshold_ms,
                chunk_count=chunk_count,
            )
        if manual_stop:
            return StreamingTurnDetectionResult(
                should_finalize=True,
                reason="manual_stop",
                manual_stop=True,
                silence_ms=observed_silence,
                silence_threshold_ms=self.silence_threshold_ms,
                chunk_count=chunk_count,
            )
        if self.enable_silence_detection and observed_silence >= self.silence_threshold_ms:
            return StreamingTurnDetectionResult(
                should_finalize=True,
                reason="silence_threshold",
                manual_stop=False,
                silence_ms=observed_silence,
                silence_threshold_ms=self.silence_threshold_ms,
                chunk_count=chunk_count,
            )
        return StreamingTurnDetectionResult(
            should_finalize=False,
            reason="waiting_for_more_audio",
            manual_stop=False,
            silence_ms=observed_silence,
            silence_threshold_ms=self.silence_threshold_ms,
            chunk_count=chunk_count,
        )
