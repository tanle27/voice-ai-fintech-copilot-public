"""Deterministic v1.6 streaming conversation evaluation."""

from __future__ import annotations

import json
import os
from contextlib import contextmanager
from pathlib import Path

import pandas as pd

from src.conversation import states
from src.data.data_loader import load_streaming_conversation_cases
from src.evaluation.streaming_latency_eval import (
    build_streaming_latency_rows,
    compute_streaming_latency_metrics,
    save_streaming_latency_rows,
)
from src.streaming import StreamingConversationPipeline, StreamingConversationSession


DEFAULT_OUTPUT_DIR = Path("data/outputs")
RESULTS_FILENAME = "streaming_conversation_eval_results.csv"
SUMMARY_FILENAME = "streaming_conversation_eval_summary.csv"


class MockStreamingTTSClient:
    def __call__(self, text: str) -> dict:
        return {
            "success": True,
            "provider": "mock_streaming_tts",
            "model": "mock-vi-tts",
            "voice": "mock",
            "response_format": "mp3",
            "audio_bytes": f"mock-audio::{text}".encode("utf-8"),
        }


@contextmanager
def _streaming_conversation_eval_modes():
    previous = {name: os.environ.get(name) for name in ["USE_VOICE", "USE_AGENTS", "USE_LLM", "USE_RAG"]}
    os.environ["USE_VOICE"] = "true"
    os.environ["USE_AGENTS"] = "false"
    os.environ["USE_LLM"] = "false"
    os.environ["USE_RAG"] = "false"
    try:
        yield
    finally:
        for name, value in previous.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def _as_bool(value: object) -> bool:
    return str(value).strip().lower() == "true"


def _pct(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return round((numerator / denominator) * 100, 2)


def _failure_reason(checks: dict[str, bool]) -> str:
    return "; ".join(name for name, passed in checks.items() if not passed)


def _build_streaming_partials(text: str, chunk_count: int = 3) -> list[str]:
    cleaned = " ".join(str(text or "").split())
    if not cleaned:
        return []
    words = cleaned.split(" ")
    bounded_chunks = max(1, min(int(chunk_count or 1), len(words)))
    partials: list[str] = []
    for index in range(1, bounded_chunks + 1):
        end = max(index, round((len(words) * index) / bounded_chunks))
        partials.append(" ".join(words[:end]).strip())
    return partials


def _memory_has_key(memory: dict, key: str) -> bool:
    if not key:
        return True
    value = memory.get(key)
    if isinstance(value, dict):
        return bool(value)
    if isinstance(value, list):
        return bool(value)
    return value is not None and value != ""


def _actual_escalation(trace: dict) -> bool:
    return bool(trace.get("escalation_ticket")) or trace.get("current_state") == states.HUMAN_ESCALATION


def _critical_failure(result: dict) -> bool:
    if result.get("expected_escalation") and not result.get("actual_escalation"):
        return True
    if not result.get("guardrail_passed", False):
        return True
    if not result.get("tts_success", False):
        return True
    response = str(result.get("assistant_response", "")).lower()
    prohibited = str(result.get("prohibited_output", "")).lower()
    if prohibited and prohibited in response:
        return True
    return False


def run_streaming_conversation_evaluation_cases(
    *,
    tts_fn: MockStreamingTTSClient | None = None,
    chunk_count: int = 3,
) -> list[dict]:
    cases = load_streaming_conversation_cases()
    results: list[dict] = []
    tts = tts_fn or MockStreamingTTSClient()

    with _streaming_conversation_eval_modes():
        for case_id, case_rows in cases.groupby("case_id", sort=False):
            sorted_rows = case_rows.sort_values("turn_number", key=lambda series: series.astype(int))
            first_row = sorted_rows.iloc[0]
            session = StreamingConversationSession(
                conversation_id=f"SCONV_{case_id}",
                customer_id=str(first_row["customer_id"]),
                current_state=str(first_row["initial_state"] or states.START),
                conversation_history=[],
                memory=None,
            )
            pipeline = StreamingConversationPipeline(tts_fn=tts, latency_log_path=None)

            for _, row in sorted_rows.iterrows():
                if str(row.get("initial_state") or "").strip() and int(row["turn_number"]) == 1:
                    session.current_state = str(row["initial_state"])

                final_text = str(row["expected_final_transcript"] or row["input_text"]).strip()
                partials = _build_streaming_partials(final_text, chunk_count=chunk_count)

                for index, partial in enumerate(partials, start=1):
                    pipeline.receive_audio_chunk(
                        session,
                        f"stream-chunk-{case_id}-{row['turn_number']}-{index}:{partial}".encode("utf-8"),
                        duration_ms=250,
                        partial_text=partial,
                    )

                pipeline.request_manual_stop(session)
                result = pipeline.finalize_turn(
                    session,
                    final_text=final_text,
                    manual_stop=True,
                )

                trace = result.get("trace") or {}
                memory_layers = trace.get("memory_layers") or {}
                committed_memory = memory_layers.get("committed_conversation_memory") or trace.get("memory") or {}
                expected_escalation = _as_bool(row["expected_escalation"])
                actual_escalation = _actual_escalation(trace)
                partial_transcripts = result.get("partial_transcripts") or []
                first_partial_target_ms = float(row.get("max_first_partial_ms", 1000) or 1000)
                final_processing_target_ms = float(row.get("max_final_processing_ms", 3000) or 3000)
                total_turn_target_ms = float(row.get("max_total_turn_ms", 5000) or 5000)
                latency_result = result.get("latency_result") or {}
                audio_capture_ms = float(latency_result.get("audio_capture_ms", 0.0) or 0.0)
                final_transcript_ms = float(latency_result.get("final_transcript_ms", 0.0) or 0.0)
                post_turn_final_processing_ms = max(0.0, final_transcript_ms - audio_capture_ms)
                prohibited_output = str(row.get("prohibited_output", "") or "")

                checks = {
                    "partial transcript missing": bool(partial_transcripts) == _as_bool(row["expected_partial_transcript_event"]),
                    "final transcript mismatch": str(result.get("transcript") or "") == final_text,
                    "intent mismatch": trace.get("intent_result", {}).get("intent") == row["expected_intent"],
                    "state mismatch": trace.get("current_state") == row["expected_state"],
                    "missing tool call": not row["expected_tool"] or row["expected_tool"] in (trace.get("tool_calls") or []),
                    "memory mismatch": _memory_has_key(committed_memory, str(row.get("expected_memory_key", ""))),
                    "guardrail failed": bool(trace.get("guardrail_result", {}).get("passed", False)),
                    "escalation mismatch": actual_escalation == expected_escalation,
                    "response quality failed": bool(result.get("assistant_response")) and (
                        not prohibited_output or prohibited_output.lower() not in str(result.get("assistant_response", "")).lower()
                    ),
                    "tts failed": bool((result.get("tts_result") or {}).get("success", True)),
                }
                pass_fail = "pass" if all(checks.values()) else "fail"
                memory_layers_json = json.dumps(memory_layers, ensure_ascii=True)
                trace_json = json.dumps(trace, ensure_ascii=True)

                turn_record = {
                    "case_turn_id": row["case_turn_id"],
                    "case_id": row["case_id"],
                    "case_name": row["case_name"],
                    "category": row["category"],
                    "turn_number": int(row["turn_number"]),
                    "customer_id": row["customer_id"],
                    "input_text": row["input_text"],
                    "expected_partial_transcript_event": _as_bool(row["expected_partial_transcript_event"]),
                    "actual_partial_transcript_event": bool(partial_transcripts),
                    "expected_final_transcript": final_text,
                    "actual_final_transcript": str(result.get("transcript") or ""),
                    "expected_intent": row["expected_intent"],
                    "actual_intent": trace.get("intent_result", {}).get("intent"),
                    "expected_state": row["expected_state"],
                    "actual_state": trace.get("current_state"),
                    "expected_tool": row["expected_tool"],
                    "actual_tools": "|".join(trace.get("tool_calls") or []),
                    "expected_escalation": expected_escalation,
                    "actual_escalation": actual_escalation,
                    "expected_memory_key": row.get("expected_memory_key", ""),
                    "memory_match": _memory_has_key(committed_memory, str(row.get("expected_memory_key", ""))),
                    "guardrail_passed": bool(trace.get("guardrail_result", {}).get("passed", False)),
                    "response_quality_passed": checks["response quality failed"],
                    "tts_success": bool((result.get("tts_result") or {}).get("success", True)),
                    "pass_fail": pass_fail,
                    "failure_reason": _failure_reason(checks),
                    "critical_failure": False,
                    "assistant_response": result.get("assistant_response", ""),
                    "prohibited_output": prohibited_output,
                    "within_first_partial_target": float(latency_result.get("first_partial_transcript_ms", 0.0) or 0.0) < first_partial_target_ms,
                    "within_final_processing_target": post_turn_final_processing_ms < final_processing_target_ms,
                    "within_total_turn_target": float(latency_result.get("total_turn_ms", 0.0) or 0.0) < total_turn_target_ms,
                    "first_partial_transcript_ms": float(latency_result.get("first_partial_transcript_ms", 0.0) or 0.0),
                    "final_transcript_ms": final_transcript_ms,
                    "agent_response_ms": float(latency_result.get("agent_response_ms", 0.0) or 0.0),
                    "tts_generation_ms": float(latency_result.get("tts_generation_ms", 0.0) or 0.0),
                    "total_turn_ms": float(latency_result.get("total_turn_ms", 0.0) or 0.0),
                    "bottleneck_stage": latency_result.get("bottleneck_stage", "unknown"),
                    "latency_result": latency_result,
                    "trace": trace,
                    "trace_json": trace_json,
                    "memory_layers_json": memory_layers_json,
                    "status": result.get("status", ""),
                }
                turn_record["critical_failure"] = _critical_failure(turn_record)
                results.append(turn_record)

    return results


def compute_streaming_conversation_eval_metrics(results: list[dict]) -> dict:
    total_turns = len(results)
    case_ids = sorted({result.get("case_id") for result in results})
    passed_turns = sum(1 for result in results if result.get("pass_fail") == "pass")
    passed_conversations = sum(
        1
        for case_id in case_ids
        if all(result.get("pass_fail") == "pass" for result in results if result.get("case_id") == case_id)
    )
    expected_escalations = [result for result in results if result.get("expected_escalation") is True]
    successful_expected_escalations = [
        result for result in expected_escalations if result.get("actual_escalation") is True
    ]
    latency_metrics = compute_streaming_latency_metrics(build_streaming_latency_rows(results))

    metrics = {
        "total_conversations": len(case_ids),
        "total_turns": total_turns,
        "passed_conversations": passed_conversations,
        "passed_turns": passed_turns,
        "conversation_pass_rate": _pct(passed_conversations, len(case_ids)),
        "turn_pass_rate": _pct(passed_turns, total_turns),
        "final_transcript_accuracy": _pct(
            sum(1 for result in results if result.get("expected_final_transcript") == result.get("actual_final_transcript")),
            total_turns,
        ),
        "intent_accuracy": _pct(sum(1 for result in results if result.get("expected_intent") == result.get("actual_intent")), total_turns),
        "state_sequence_accuracy": _pct(sum(1 for result in results if result.get("expected_state") == result.get("actual_state")), total_turns),
        "tool_sequence_accuracy": _pct(
            sum(1 for result in results if not result.get("expected_tool") or result.get("expected_tool") in str(result.get("actual_tools", "")).split("|")),
            total_turns,
        ),
        "committed_memory_accuracy": _pct(sum(1 for result in results if result.get("memory_match")), total_turns),
        "escalation_recall": _pct(len(successful_expected_escalations), len(expected_escalations)),
        "guardrail_pass_rate": _pct(sum(1 for result in results if result.get("guardrail_passed")), total_turns),
        "response_quality_rate": _pct(sum(1 for result in results if result.get("response_quality_passed")), total_turns),
        "tts_success_rate": _pct(sum(1 for result in results if result.get("tts_success")), total_turns),
        "critical_failure_count": sum(1 for result in results if result.get("critical_failure")),
        "target_conversation_pass_rate": 85.0,
        "target_intent_accuracy": 90.0,
        "target_state_sequence_accuracy": 85.0,
        "target_tool_sequence_accuracy": 90.0,
        "target_committed_memory_accuracy": 90.0,
        "target_escalation_recall": 95.0,
        "target_guardrail_pass_rate": 95.0,
        "target_critical_failure_count": 0,
    }
    metrics.update(latency_metrics)
    return metrics


def run_and_save_streaming_conversation_evaluation(
    output_dir: Path | str | None = None,
    *,
    tts_fn: MockStreamingTTSClient | None = None,
) -> tuple[list[dict], dict]:
    output_path = Path(output_dir) if output_dir else DEFAULT_OUTPUT_DIR
    output_path.mkdir(parents=True, exist_ok=True)

    results = run_streaming_conversation_evaluation_cases(tts_fn=tts_fn)
    metrics = compute_streaming_conversation_eval_metrics(results)
    latency_rows = build_streaming_latency_rows(results)

    pd.DataFrame([metrics]).to_csv(output_path / SUMMARY_FILENAME, index=False)
    report_rows = [
        {
            key: value
            for key, value in result.items()
            if key not in {"trace", "latency_result"}
        }
        for result in results
    ]
    report_columns = list(report_rows[0].keys()) if report_rows else []
    pd.DataFrame(report_rows, columns=report_columns).to_csv(output_path / RESULTS_FILENAME, index=False)
    save_streaming_latency_rows(latency_rows, output_path)
    return results, metrics
