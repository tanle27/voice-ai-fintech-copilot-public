"""Turn detection primitives for the v1.2 prototype."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TurnDetectionResult:
    should_finalize: bool
    reason: str
    manual_stop: bool = False
    silence_ms: int = 0
    silence_threshold_ms: int = 0


@dataclass
class TurnDetector:
    """Manual-stop first turn detector with a placeholder silence threshold."""

    silence_threshold_ms: int = 900
    enable_silence_detection: bool = False

    def evaluate(
        self,
        *,
        has_audio: bool,
        manual_stop: bool = False,
        silence_ms: int | None = None,
    ) -> TurnDetectionResult:
        observed_silence = max(0, int(silence_ms or 0))
        if not has_audio:
            return TurnDetectionResult(
                should_finalize=False,
                reason="no_audio",
                manual_stop=manual_stop,
                silence_ms=observed_silence,
                silence_threshold_ms=self.silence_threshold_ms,
            )
        if manual_stop:
            return TurnDetectionResult(
                should_finalize=True,
                reason="manual_stop",
                manual_stop=True,
                silence_ms=observed_silence,
                silence_threshold_ms=self.silence_threshold_ms,
            )
        if self.enable_silence_detection and observed_silence >= self.silence_threshold_ms:
            return TurnDetectionResult(
                should_finalize=True,
                reason="silence_threshold",
                manual_stop=False,
                silence_ms=observed_silence,
                silence_threshold_ms=self.silence_threshold_ms,
            )
        return TurnDetectionResult(
            should_finalize=False,
            reason="waiting_for_more_audio",
            manual_stop=False,
            silence_ms=observed_silence,
            silence_threshold_ms=self.silence_threshold_ms,
        )
