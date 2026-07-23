"""Latency helpers for v1.6 streaming conversation evaluation."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


DEFAULT_OUTPUT_DIR = Path("data/outputs")
LATENCY_FILENAME = "streaming_conversation_latency.csv"

LATENCY_STAGE_FIELDS = [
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
]


def build_streaming_latency_rows(results: list[dict]) -> list[dict]:
    rows: list[dict] = []
    for result in results:
        latency = result.get("latency_result") or {}
        row = {
            "case_turn_id": result.get("case_turn_id", ""),
            "case_id": result.get("case_id", ""),
            "category": result.get("category", ""),
            "turn_number": int(result.get("turn_number", 0) or 0),
            "conversation_id": latency.get("conversation_id", result.get("conversation_id", "")),
            "turn_id": latency.get("turn_id", result.get("turn_id", "")),
            "status": result.get("status", ""),
            "pass_fail": result.get("pass_fail", ""),
            "bottleneck_stage": latency.get("bottleneck_stage", "unknown"),
            "success": bool(latency.get("success", result.get("success", False))),
        }
        for field_name in LATENCY_STAGE_FIELDS:
            row[field_name] = float(latency.get(field_name, 0.0) or 0.0)
        row["post_turn_final_processing_ms"] = round(
            max(0.0, row["final_transcript_ms"] - row["audio_capture_ms"]),
            3,
        )
        row["within_first_partial_target"] = bool(result.get("within_first_partial_target", False))
        row["within_final_processing_target"] = bool(result.get("within_final_processing_target", False))
        row["within_total_turn_target"] = bool(result.get("within_total_turn_target", False))
        rows.append(row)
    return rows


def compute_streaming_latency_metrics(rows: list[dict]) -> dict:
    total = len(rows)
    if total == 0:
        return {
            "total_turns": 0,
            "average_first_partial_transcript_ms": 0.0,
            "average_final_transcript_ms": 0.0,
            "average_agent_response_ms": 0.0,
            "average_tts_generation_ms": 0.0,
            "average_total_turn_ms": 0.0,
            "first_partial_target_rate": 0.0,
            "final_processing_target_rate": 0.0,
            "total_turn_target_rate": 0.0,
            "most_common_bottleneck_stage": "unknown",
        }

    def _avg(field_name: str) -> float:
        return round(sum(float(row.get(field_name, 0.0)) for row in rows) / total, 3)

    bottleneck_counts: dict[str, int] = {}
    for row in rows:
        stage = str(row.get("bottleneck_stage", "unknown") or "unknown")
        bottleneck_counts[stage] = bottleneck_counts.get(stage, 0) + 1

    return {
        "total_turns": total,
        "average_first_partial_transcript_ms": _avg("first_partial_transcript_ms"),
        "average_final_transcript_ms": _avg("final_transcript_ms"),
        "average_agent_response_ms": _avg("agent_response_ms"),
        "average_tts_generation_ms": _avg("tts_generation_ms"),
        "average_total_turn_ms": _avg("total_turn_ms"),
        "first_partial_target_rate": round(
            (sum(1 for row in rows if row.get("within_first_partial_target")) / total) * 100,
            2,
        ),
        "final_processing_target_rate": round(
            (sum(1 for row in rows if row.get("within_final_processing_target")) / total) * 100,
            2,
        ),
        "total_turn_target_rate": round(
            (sum(1 for row in rows if row.get("within_total_turn_target")) / total) * 100,
            2,
        ),
        "most_common_bottleneck_stage": max(
            bottleneck_counts,
            key=bottleneck_counts.get,
        ) if bottleneck_counts else "unknown",
    }


def save_streaming_latency_rows(rows: list[dict], output_dir: Path | str | None = None) -> Path:
    output_path = Path(output_dir) if output_dir else DEFAULT_OUTPUT_DIR
    output_path.mkdir(parents=True, exist_ok=True)
    path = output_path / LATENCY_FILENAME
    pd.DataFrame(rows).to_csv(path, index=False)
    return path


def load_streaming_latency_rows(output_dir: Path | str | None = None) -> list[dict]:
    output_path = Path(output_dir) if output_dir else DEFAULT_OUTPUT_DIR
    path = output_path / LATENCY_FILENAME
    if not path.exists() or path.stat().st_size == 0:
        return []
    return pd.read_csv(path).to_dict("records")
