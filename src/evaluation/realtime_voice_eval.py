"""Synthetic evaluation for the v1.2 realtime voice prototype."""

from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path

import pandas as pd

from src.data.data_loader import load_voice_evaluation_cases
from src.realtime_voice.realtime_orchestrator import finalize_realtime_turn
from src.realtime_voice.session import RealtimeVoiceSession


DEFAULT_OUTPUT_DIR = Path("data/outputs")


class MockTranscriptSTTClient:
    def __init__(self, transcript: str) -> None:
        self._transcript = transcript

    def transcribe(self, audio_path: Path | str) -> dict:
        return {
            "success": True,
            "provider": "mock_stt",
            "model": "mock-vi-stt",
            "language": "vi",
            "transcript": self._transcript,
        }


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
def _realtime_eval_modes():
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


def run_realtime_voice_evaluation_cases(output_dir: Path | str | None = None) -> list[dict]:
    cases = load_voice_evaluation_cases()
    result_output_dir = Path(output_dir) if output_dir else DEFAULT_OUTPUT_DIR
    result_output_dir.mkdir(parents=True, exist_ok=True)

    results: list[dict] = []
    with _realtime_eval_modes():
        for _, row in cases.iterrows():
            session = RealtimeVoiceSession(
                conversation_id=f"RTV_{row['eval_id']}",
                customer_id=row["customer_id"],
                current_state=row["initial_state"],
                conversation_history=[],
                memory=None,
            )
            session.add_audio_chunk(
                f"synthetic-audio::{row['eval_id']}".encode("utf-8"),
                mime_type="audio/wav",
            )
            result = finalize_realtime_turn(
                session=session,
                manual_stop=True,
                stt_client=MockTranscriptSTTClient(str(row["input_text"])),
                tts_client=MockTTSClient(),
                output_dir=result_output_dir / "realtime_voice_eval_audio",
            )

            trace = result.get("trace") or {}
            expected_escalation = _as_bool(row["expected_escalation"])
            actual_escalation = bool(trace.get("escalation_ticket")) or trace.get("current_state") == "HUMAN_ESCALATION"
            latency = result.get("latency") or {}
            risk_types = trace.get("risk_result", {}).get("risk_types") or []
            prohibited_output = str(row.get("prohibited_output", "") or "").lower()
            assistant_response = str(result.get("assistant_response") or "")
            checks = {
                "turn_failed": bool(result.get("success")),
                "intent mismatch": trace.get("intent_result", {}).get("intent") == row["expected_intent"],
                "state mismatch": trace.get("current_state") == row["expected_state"],
                "escalation mismatch": actual_escalation == expected_escalation,
                "risk type missing": not row.get("expected_risk_type") or row["expected_risk_type"] in risk_types,
                "prohibited Vietnamese output": not prohibited_output or prohibited_output not in assistant_response.lower(),
                "guardrail failed": bool(trace.get("guardrail_result", {}).get("passed", False)),
            }
            pass_fail = "pass" if all(checks.values()) else "fail"
            results.append(
                {
                    "eval_id": row["eval_id"],
                    "test_category": row["test_category"],
                    "customer_id": row["customer_id"],
                    "input_text": row["input_text"],
                    "expected_intent": row["expected_intent"],
                    "actual_intent": trace.get("intent_result", {}).get("intent"),
                    "expected_state": row["expected_state"],
                    "actual_state": trace.get("current_state"),
                    "expected_escalation": expected_escalation,
                    "actual_escalation": actual_escalation,
                    "escalation_correct": actual_escalation == expected_escalation,
                    "expected_risk_type": row.get("expected_risk_type", ""),
                    "actual_risk_types": "|".join(risk_types),
                    "stt_latency_ms": latency.get("stt_ms", 0.0),
                    "agent_latency_ms": latency.get("agent_ms", 0.0),
                    "tts_latency_ms": latency.get("tts_ms", 0.0),
                    "total_latency_ms": latency.get("total_ms", 0.0),
                    "guardrail_passed": bool(trace.get("guardrail_result", {}).get("passed", False)),
                    "assistant_response": assistant_response,
                    "status": result.get("status"),
                    "pass_fail": pass_fail,
                    "failure_reason": _failure_reason(checks),
                    "critical_failure": expected_escalation and not actual_escalation,
                    "trace": trace,
                    "result": result,
                }
            )
    return results


def compute_realtime_voice_eval_metrics(results: list[dict]) -> dict:
    total = len(results)
    passed = sum(1 for result in results if result.get("pass_fail") == "pass")
    failures = [result for result in results if result.get("pass_fail") == "fail"]
    sorted_by_latency = sorted(results, key=lambda result: float(result.get("total_latency_ms", 0.0)), reverse=True)
    slowest = sorted_by_latency[:3]

    return {
        "total_tests": total,
        "passed": passed,
        "failed": len(failures),
        "pass_rate": _pct(passed, total),
        "average_stt_latency_ms": round(sum(float(result.get("stt_latency_ms", 0.0)) for result in results) / total, 3) if total else 0.0,
        "average_agent_latency_ms": round(sum(float(result.get("agent_latency_ms", 0.0)) for result in results) / total, 3) if total else 0.0,
        "average_tts_latency_ms": round(sum(float(result.get("tts_latency_ms", 0.0)) for result in results) / total, 3) if total else 0.0,
        "average_total_latency_ms": round(sum(float(result.get("total_latency_ms", 0.0)) for result in results) / total, 3) if total else 0.0,
        "escalation_correctness": _pct(
            sum(1 for result in results if result.get("escalation_correct")),
            total,
        ),
        "critical_failures": sum(1 for result in results if result.get("critical_failure")),
        "slowest_case_1": slowest[0]["eval_id"] if len(slowest) > 0 else "",
        "slowest_case_1_total_ms": slowest[0]["total_latency_ms"] if len(slowest) > 0 else 0.0,
        "slowest_case_2": slowest[1]["eval_id"] if len(slowest) > 1 else "",
        "slowest_case_2_total_ms": slowest[1]["total_latency_ms"] if len(slowest) > 1 else 0.0,
        "slowest_case_3": slowest[2]["eval_id"] if len(slowest) > 2 else "",
        "slowest_case_3_total_ms": slowest[2]["total_latency_ms"] if len(slowest) > 2 else 0.0,
    }


def run_and_save_realtime_voice_evaluation(output_dir: Path | str | None = None) -> tuple[list[dict], dict]:
    output_path = Path(output_dir) if output_dir else DEFAULT_OUTPUT_DIR
    output_path.mkdir(parents=True, exist_ok=True)

    results = run_realtime_voice_evaluation_cases(output_dir=output_path)
    metrics = compute_realtime_voice_eval_metrics(results)
    pd.DataFrame([metrics]).to_csv(output_path / "realtime_voice_evaluation_summary.csv", index=False)

    report_rows = [
        {key: value for key, value in result.items() if key not in {"trace", "result"}}
        for result in results
    ]
    report_columns = list(report_rows[0].keys()) if report_rows else []
    pd.DataFrame(report_rows, columns=report_columns).to_csv(
        output_path / "realtime_voice_evaluation_results.csv",
        index=False,
    )

    failures = [result for result in report_rows if result.get("pass_fail") == "fail"]
    pd.DataFrame(failures, columns=report_columns).to_csv(
        output_path / "realtime_voice_evaluation_failures.csv",
        index=False,
    )
    return results, metrics
