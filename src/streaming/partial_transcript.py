"""Partial transcript tracking for v1.6 streaming conversation."""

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
class PartialTranscriptState:
    events: list[PartialTranscriptEvent] = field(default_factory=list)
    current_partial: str = ""
    final_text: str = ""

    def update_partial(
        self,
        text: str,
        *,
        confidence: float | None = None,
        latency_ms: float = 0.0,
    ) -> PartialTranscriptEvent:
        cleaned = str(text or "").strip()
        self.current_partial = cleaned
        event = PartialTranscriptEvent(
            sequence_id=len(self.events) + 1,
            text=cleaned,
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
        cleaned = str(text if text is not None else self.current_text()).strip()
        self.final_text = cleaned
        self.current_partial = cleaned
        event = PartialTranscriptEvent(
            sequence_id=len(self.events) + 1,
            text=cleaned,
            is_final=True,
            confidence=confidence,
            latency_ms=latency_ms,
        )
        self.events.append(event)
        return event

    def current_text(self) -> str:
        return self.final_text or self.current_partial

    def has_partial(self) -> bool:
        return bool(self.current_partial)

    def snapshot(self) -> dict:
        return {
            "current_partial": self.current_partial,
            "final_text": self.final_text,
            "current_text": self.current_text(),
            "event_count": len(self.events),
            "events": [event.snapshot() for event in self.events],
        }
