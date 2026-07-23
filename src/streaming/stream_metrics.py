"""Latency metrics for v1.6 streaming conversation."""

from __future__ import annotations

import csv
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from time import perf_counter


STREAMING_STAGE_FIELDS = (
    "audio_capture_ms",
    "first_audio_chunk_ms",
    "first_partial_transcript_ms",
    "final_transcript_ms",
    "intent_classification_ms",
    "risk_detection_ms",
    "tool_call_ms",
    "rag_retrieval_ms",
    "agent_response_ms",
    "tts_generation_ms",
    "first_audio_response_ms",
    "total_turn_ms",
)

LEGACY_STREAMING_FIELD_ALIASES = {
    "time_to_first_partial_ms": "first_partial_transcript_ms",
    "time_to_final_transcript_ms": "final_transcript_ms",
    "agent_ms": "agent_response_ms",
    "tts_ms": "tts_generation_ms",
    "total_ms": "total_turn_ms",
}

LEGACY_STREAMING_EXTRA_FIELDS = (
    "time_to_first_partial_ms",
    "time_to_final_transcript_ms",
    "speech_end_to_final_ms",
    "final_to_agent_start_ms",
    "agent_ms",
    "tts_ms",
    "total_ms",
)

STREAMING_LATENCY_RESULT_FIELDS = (
    "conversation_id",
    "turn_id",
    *STREAMING_STAGE_FIELDS,
    "bottleneck_stage",
    "success",
)

DEFAULT_STREAMING_LATENCY_LOG_PATH = Path("data/outputs/streaming_conversation_latency.csv")


@dataclass
class StreamingLatencyMetrics:
    values: dict[str, float] = field(
        default_factory=lambda: {field_name: 0.0 for field_name in STREAMING_STAGE_FIELDS}
    )
    _started_at: float = field(default_factory=perf_counter, repr=False)
    _speech_ended_at: float | None = field(default=None, repr=False)
    _agent_started_at: float | None = field(default=None, repr=False)
    _audio_capture_duration_ms: float = field(default=0.0, repr=False)

    def elapsed_ms(self) -> float:
        return round((perf_counter() - self._started_at) * 1000, 3)

    def mark(self, field_name: str, value_ms: float | None = None) -> None:
        normalized_field_name = LEGACY_STREAMING_FIELD_ALIASES.get(field_name, field_name)
        if normalized_field_name not in STREAMING_STAGE_FIELDS:
            raise ValueError(f"Unsupported streaming metric field: {field_name}")
        value = self.elapsed_ms() if value_ms is None else value_ms
        self.values[normalized_field_name] = round(max(0.0, float(value)), 3)

    def add_audio_capture_duration(self, duration_ms: int | float) -> None:
        duration = max(0.0, float(duration_ms or 0.0))
        self._audio_capture_duration_ms += duration
        if duration:
            self.mark("audio_capture_ms", self._audio_capture_duration_ms)

    def mark_first_audio_chunk_if_needed(self) -> None:
        if self.values["first_audio_chunk_ms"] == 0.0:
            self.mark("first_audio_chunk_ms")

    def mark_first_partial_if_needed(self) -> None:
        if self.values["first_partial_transcript_ms"] == 0.0:
            self.mark("first_partial_transcript_ms")

    def mark_speech_end(self) -> None:
        self._speech_ended_at = perf_counter()
        if self.values["audio_capture_ms"] == 0.0:
            self.mark("audio_capture_ms")

    def mark_final_transcript(self) -> None:
        self.mark("final_transcript_ms")
        if self._speech_ended_at is not None:
            self.values["speech_end_to_final_ms"] = round(
                max(0.0, (perf_counter() - self._speech_ended_at) * 1000),
                3,
            )

    def mark_agent_start(self) -> None:
        self._agent_started_at = perf_counter()
        final_transcript_ms = self.values.get("final_transcript_ms", 0.0)
        self.values["final_to_agent_start_ms"] = round(
            max(0.0, self.elapsed_ms() - final_transcript_ms),
            3,
        )

    def mark_first_audio_response(self) -> None:
        self.mark("first_audio_response_ms")

    def apply_copilot_trace_timings(self, trace: dict | None, fallback_agent_ms: float | None = None) -> None:
        latency = {}
        if isinstance(trace, dict):
            latency = trace.get("latency") or trace.get("latency_metrics") or {}
        for field_name in (
            "intent_classification_ms",
            "risk_detection_ms",
            "tool_call_ms",
            "rag_retrieval_ms",
            "agent_response_ms",
        ):
            value = latency.get(field_name)
            if value is not None:
                self.mark(field_name, float(value))
        if fallback_agent_ms is not None and self.values["agent_response_ms"] == 0.0:
            self.mark("agent_response_ms", fallback_agent_ms)

    def finish(self) -> dict:
        self.mark("total_turn_ms")
        return self.snapshot()

    @contextmanager
    def measure(self, field_name: str):
        started_at = perf_counter()
        try:
            yield
        finally:
            self.mark(field_name, (perf_counter() - started_at) * 1000)

    def snapshot(self, *, include_legacy_aliases: bool = True) -> dict:
        snapshot = {
            field_name: round(float(self.values.get(field_name, 0.0)), 3)
            for field_name in STREAMING_STAGE_FIELDS
        }
        if include_legacy_aliases:
            snapshot.update(self._legacy_snapshot())
        return snapshot

    def structured_result(self, *, conversation_id: str, turn_id: str, success: bool) -> dict:
        result = {
            "conversation_id": conversation_id,
            "turn_id": turn_id,
            **{field_name: round(float(self.values.get(field_name, 0.0)), 3) for field_name in STREAMING_STAGE_FIELDS},
            "bottleneck_stage": self.bottleneck_stage(),
            "success": bool(success),
        }
        return result

    def bottleneck_stage(self) -> str:
        candidates = {
            field_name: float(self.values.get(field_name, 0.0))
            for field_name in STREAMING_STAGE_FIELDS
            if field_name != "total_turn_ms"
        }
        if not candidates:
            return "unknown"
        stage, value = max(candidates.items(), key=lambda item: item[1])
        return stage if value > 0 else "unknown"

    def _legacy_snapshot(self) -> dict:
        return {
            "time_to_first_partial_ms": self.values.get("first_partial_transcript_ms", 0.0),
            "time_to_final_transcript_ms": self.values.get("final_transcript_ms", 0.0),
            "speech_end_to_final_ms": self.values.get("speech_end_to_final_ms", 0.0),
            "final_to_agent_start_ms": self.values.get("final_to_agent_start_ms", 0.0),
            "agent_ms": self.values.get("agent_response_ms", 0.0),
            "tts_ms": self.values.get("tts_generation_ms", 0.0),
            "total_ms": self.values.get("total_turn_ms", 0.0),
        }


def append_streaming_latency_log(
    latency_result: dict,
    output_path: Path | str = DEFAULT_STREAMING_LATENCY_LOG_PATH,
) -> Path:
    """Append one structured latency row for offline review."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {field_name: latency_result.get(field_name, "") for field_name in STREAMING_LATENCY_RESULT_FIELDS}
    write_header = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(STREAMING_LATENCY_RESULT_FIELDS))
        if write_header:
            writer.writeheader()
        writer.writerow(row)
    return path
