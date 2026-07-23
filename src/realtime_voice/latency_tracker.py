"""Latency accounting for near-real-time voice turns."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass, field
from time import perf_counter
from typing import Iterator


LATENCY_FIELDS = ("audio_capture_ms", "stt_ms", "agent_ms", "tts_ms", "total_ms")


@dataclass
class LatencyTracker:
    timings: dict[str, float] = field(
        default_factory=lambda: {field_name: 0.0 for field_name in LATENCY_FIELDS}
    )
    _started_at: float = field(default_factory=perf_counter)

    def record(self, field_name: str, elapsed_ms: float) -> None:
        if field_name not in LATENCY_FIELDS:
            raise ValueError(f"Unsupported latency field: {field_name}")
        self.timings[field_name] = round(max(0.0, float(elapsed_ms)), 3)

    @contextmanager
    def stage(self, field_name: str) -> Iterator[None]:
        started_at = perf_counter()
        try:
            yield
        finally:
            self.record(field_name, (perf_counter() - started_at) * 1000)

    def finish(self) -> dict:
        self.record("total_ms", (perf_counter() - self._started_at) * 1000)
        return self.snapshot()

    def snapshot(self) -> dict:
        return {field_name: round(float(self.timings.get(field_name, 0.0)), 3) for field_name in LATENCY_FIELDS}


def empty_latency() -> dict:
    return {field_name: 0.0 for field_name in LATENCY_FIELDS}
