"""Interruption detection primitives for v1.4 barge-in."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class InterruptionDetectionResult:
    detected: bool
    reason: str
    confidence: float = 0.0
    source: str = "manual"
    vad_enabled: bool = False

    def snapshot(self) -> dict:
        return {
            "detected": self.detected,
            "reason": self.reason,
            "confidence": round(float(self.confidence), 3),
            "source": self.source,
            "vad_enabled": self.vad_enabled,
        }


@dataclass
class InterruptionDetector:
    vad_enabled: bool = False
    vad_threshold: float = 0.7

    def detect(
        self,
        *,
        manual_interrupt: bool = False,
        vad_score: float | None = None,
        assistant_speaking: bool = False,
    ) -> InterruptionDetectionResult:
        if not assistant_speaking:
            return InterruptionDetectionResult(
                detected=False,
                reason="assistant_not_speaking",
                source="none",
                vad_enabled=self.vad_enabled,
            )
        if manual_interrupt:
            return InterruptionDetectionResult(
                detected=True,
                reason="manual_interrupt",
                confidence=1.0,
                source="manual",
                vad_enabled=self.vad_enabled,
            )
        if not self.vad_enabled:
            return InterruptionDetectionResult(
                detected=False,
                reason="vad_not_enabled",
                source="vad_placeholder",
                vad_enabled=False,
            )
        observed_score = max(0.0, float(vad_score or 0.0))
        detected = observed_score >= self.vad_threshold
        return InterruptionDetectionResult(
            detected=detected,
            reason="vad_threshold_met" if detected else "vad_below_threshold",
            confidence=observed_score,
            source="vad_placeholder",
            vad_enabled=True,
        )
