"""Synthetic evaluation for the v1.3 streaming STT prototype."""

from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path

import pandas as pd

from src.data.data_loader import load_voice_evaluation_cases
from src.streaming_voice.stream_session import STREAMING_LATENCY_FIELDS, StreamingVoiceSession
from src.streaming_voice.streaming_orchestrator import finalize_stream_turn, process_stream_chunk
from src.streaming_voice.streaming_stt import SimulatedStreamingSTTClient


DEFAULT_OUTPUT_DIR = Path("data/outputs")
RESULTS_FILENAME = "streaming_stt_eval_results.csv"
SUMMARY_FILENAME = "streaming_stt_latency_summary.csv"


class MockTTSClient:
    def synthesize(self, text: str) -> dict:
        return {
            "success": True,
            "provider": "mock_tts",
            "model": "mock-vi-tts",
            "voice": "mock",
            "response_format": "mp3",
            "audio_bytes": f"mock-audio::{text}".encode("utf-8"),
        }


@contextmanager
def _streaming_eval_modes():
    previous = {name: os.environ.get(name) for name in ["USE_VOICE", "USE_AGENTS", "USE_LLM", "USE_RAG"]}
    os.environ["USE_VOICE"] = "true"
    os.environ["USE_AGENTS"] = "true"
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
    partials = []
    for index in range(1, bounded_chunks + 1):
        end = max(index, round((len(words) * index) / bounded_chunks))
        partials.append(" ".join(words[:end]).strip())
    return partials


def run_streaming_stt_evaluation_cases() -> list[dict]:
    cases = load_voice_evaluation_cases()
    results: list[dict] = []
    with _streaming_eval_modes():
        for _, row in cases.iterrows():
            session = StreamingVoiceSession(
                conversation_id=f"STV_{row['eval_id']}",
                customer_id=row["customer_id"],
                current_state=row["initial_state"],
                conversation_history=[],
                memory=None,
            )
            partials = _build_streaming_partials(str(row["input_text"]), chunk_count=3)
            stt_client = SimulatedStreamingSTTClient(
                partials=partials,
                final_text=str(row["input_text"]),
            )
            for index, partial in enumerate(partials, start=1):
                process_stream_chunk(
                    session=session,
                    audio_bytes=f"stream-chunk-{index}:{partial}".encode("utf-8"),
                    stt_client=stt_client,
                    mime_type="audio/wav",
                    duration_ms=250,
                )

            result = finalize_stream_turn(
                session=session,
                stt_client=stt_client,
                manual_stop=True,
                tts_client=MockTTSClient(),
            )

            trace = result.get("trace") or {}
            expected_escalation = _as_bool(row["expected_escalation"])
            actual_escalation = bool(trace.get("escalation_ticket")) or trace.get("current_state") == "HUMAN_ESCALATION"
            risk_types = trace.get("risk_result", {}).get("risk_types") or []
            latency = result.get("latency") or {}
            final_transcript = str(result.get("transcript") or "")
            partial_events = result.get("partial_transcripts") or []
            checks = {
                "partial transcript missing": bool(partial_events),
                "final transcript mismatch": final_transcript == str(row["input_text"]).strip(),
                "intent mismatch": trace.get("intent_result", {}).get("intent") == row["expected_intent"],
                "escalation mismatch": actual_escalation == expected_escalation,
                "state mismatch": trace.get("current_state") == row["expected_state"],
                "risk type missing": not row.get("expected_risk_type") or row["expected_risk_type"] in risk_types,
                "turn failed": bool(result.get("success")),
            }
            pass_fail = "pass" if all(checks.values()) else "fail"
            results.append(
                {
                    "eval_id": row["eval_id"],
                    "test_category": row["test_category"],
                    "customer_id": row["customer_id"],
                    "input_text": row["input_text"],
                    "partial_transcript_available": bool(partial_events),
                    "partial_transcript_count": len(partial_events),
                    "final_transcript": final_transcript,
                    "final_transcript_correct": final_transcript == str(row["input_text"]).strip(),
                    "expected_intent": row["expected_intent"],
                    "actual_intent": trace.get("intent_result", {}).get("intent"),
                    "intent_correct": trace.get("intent_result", {}).get("intent") == row["expected_intent"],
                    "expected_state": row["expected_state"],
                    "actual_state": trace.get("current_state"),
                    "expected_escalation": expected_escalation,
                    "actual_escalation": actual_escalation,
                    "escalation_correct": actual_escalation == expected_escalation,
                    "first_partial_transcript_ms": latency.get("first_partial_transcript_ms", 0.0),
                    "final_transcript_ms": latency.get("final_transcript_ms", 0.0),
                    "agent_ms": latency.get("agent_ms", 0.0),
                    "tts_ms": latency.get("tts_ms", 0.0),
                    "total_ms": latency.get("total_ms", 0.0),
                    "status": result.get("status"),
                    "pass_fail": pass_fail,
                    "failure_reason": _failure_reason(checks),
                    "critical_failure": expected_escalation and not actual_escalation,
                    "trace": trace,
                    "result": result,
                }
            )
    return results


def compute_streaming_stt_eval_metrics(results: list[dict]) -> dict:
    total = len(results)
    passed = sum(1 for result in results if result.get("pass_fail") == "pass")
    return {
        "total_tests": total,
        "passed": passed,
        "failed": total - passed,
        "pass_rate": _pct(passed, total),
        "partial_transcript_availability_rate": _pct(
            sum(1 for result in results if result.get("partial_transcript_available")),
            total,
        ),
        "final_transcript_correctness_rate": _pct(
            sum(1 for result in results if result.get("final_transcript_correct")),
            total,
        ),
        "intent_correctness_rate": _pct(
            sum(1 for result in results if result.get("intent_correct")),
            total,
        ),
        "escalation_correctness_rate": _pct(
            sum(1 for result in results if result.get("escalation_correct")),
            total,
        ),
        "average_first_partial_transcript_ms": round(
            sum(float(result.get("first_partial_transcript_ms", 0.0)) for result in results) / total, 3
        ) if total else 0.0,
        "average_final_transcript_ms": round(
            sum(float(result.get("final_transcript_ms", 0.0)) for result in results) / total, 3
        ) if total else 0.0,
        "average_total_ms": round(
            sum(float(result.get("total_ms", 0.0)) for result in results) / total, 3
        ) if total else 0.0,
        "critical_failures": sum(1 for result in results if result.get("critical_failure")),
    }


def run_and_save_streaming_stt_evaluation(output_dir: Path | str | None = None) -> tuple[list[dict], dict]:
    output_path = Path(output_dir) if output_dir else DEFAULT_OUTPUT_DIR
    output_path.mkdir(parents=True, exist_ok=True)

    results = run_streaming_stt_evaluation_cases()
    metrics = compute_streaming_stt_eval_metrics(results)

    pd.DataFrame(
        [{key: metrics[key] for key in metrics}],
        columns=list(metrics.keys()),
    ).to_csv(output_path / SUMMARY_FILENAME, index=False)

    report_rows = [{key: value for key, value in result.items() if key not in {"trace", "result"}} for result in results]
    report_columns = list(report_rows[0].keys()) if report_rows else []
    pd.DataFrame(report_rows, columns=report_columns).to_csv(output_path / RESULTS_FILENAME, index=False)

    return results, metrics
