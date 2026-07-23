"""Partial transcript event tracking for v1.3 streaming STT."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass(frozen=True)
class PartialTranscriptEvent:
    sequence_id: int
    text: str
    is_final: bool = False
    confidence: float | None = None
    latency_ms: float = 0.0
    created_at: str = field(default_factory=_utc_now)

    def snapshot(self) -> dict:
        return {
            "sequence_id": self.sequence_id,
            "text": self.text,
            "is_final": self.is_final,
            "confidence": self.confidence,
            "latency_ms": round(float(self.latency_ms), 3),
            "created_at": self.created_at,
        }


@dataclass
class PartialTranscriptBuffer:
    events: list[PartialTranscriptEvent] = field(default_factory=list)
    final_text: str = ""

    def add_partial(
        self,
        text: str,
        *,
        confidence: float | None = None,
        latency_ms: float = 0.0,
    ) -> PartialTranscriptEvent:
        event = PartialTranscriptEvent(
            sequence_id=len(self.events) + 1,
            text=str(text or "").strip(),
            is_final=False,
            confidence=confidence,
            latency_ms=latency_ms,
        )
        self.events.append(event)
        return event

    def confirm_final(
        self,
        text: str | None = None,
        *,
        confidence: float | None = None,
        latency_ms: float = 0.0,
    ) -> PartialTranscriptEvent:
        final_text = str(text if text is not None else self.current_text()).strip()
        self.final_text = final_text
        event = PartialTranscriptEvent(
            sequence_id=len(self.events) + 1,
            text=final_text,
            is_final=True,
            confidence=confidence,
            latency_ms=latency_ms,
        )
        self.events.append(event)
        return event

    def current_text(self) -> str:
        if self.final_text:
            return self.final_text
        for event in reversed(self.events):
            if event.text:
                return event.text
        return ""

    def first_partial_latency_ms(self) -> float:
        for event in self.events:
            if not event.is_final:
                return round(float(event.latency_ms), 3)
        return 0.0

    def snapshot(self) -> dict:
        return {
            "current_text": self.current_text(),
            "final_text": self.final_text,
            "event_count": len(self.events),
            "events": [event.snapshot() for event in self.events],
        }
