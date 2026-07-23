"""Synthetic evaluation for the v1.5 LiveKit voice room."""

from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter

import pandas as pd

from src.data.data_loader import load_voice_evaluation_cases
from src.livekit_backend.copilot_adapter import FintechCopilotLiveKitAdapter
from src.livekit_backend.sessions import DemoSessionStore
from src.livekit_backend.voice_agent_worker import LiveKitVoiceAgentWorker, SpeechTranscriptEvent


DEFAULT_OUTPUT_DIR = Path("data/outputs")
RESULTS_FILENAME = "livekit_voice_eval_results.csv"
SUMMARY_FILENAME = "livekit_voice_latency_summary.csv"


class MockRoomClient:
    def __init__(self) -> None:
        self.supports_barge_in = True
        self.join_calls: list[dict] = []
        self.speak_calls: list[dict] = []

    def join(self, *, room_name: str, participant_identity: str) -> dict:
        self.join_calls.append({"room_name": room_name, "participant_identity": participant_identity})
        return {"success": True, "room_name": room_name, "participant_identity": participant_identity}

    def speak_audio(self, *, audio_bytes: bytes, mime_type: str, metadata: dict) -> dict:
        self.speak_calls.append(
            {
                "audio_bytes": audio_bytes,
                "mime_type": mime_type,
                "metadata": metadata,
            }
        )
        return {
            "success": True,
            "mime_type": mime_type,
            "published_bytes": len(audio_bytes),
        }

    def stop_speaking(self, *, reason: str) -> dict:
        return {"success": True, "reason": reason}


class MockTTSClient:
    def synthesize(self, text: str) -> dict:
        return {
            "success": True,
            "provider": "mock_tts",
            "model": "mock-livekit-tts",
            "voice": "mock",
            "response_format": "mp3",
            "audio_bytes": f"mock-audio::{text}".encode("utf-8"),
        }


@contextmanager
def _livekit_eval_modes():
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


def run_livekit_voice_evaluation_cases() -> list[dict]:
    cases = load_voice_evaluation_cases()
    results: list[dict] = []

    with _livekit_eval_modes():
        for _, row in cases.iterrows():
            room_client = MockRoomClient()
            session_store = DemoSessionStore()
            session = session_store.create_session(customer_id=row["customer_id"])
            session.current_state = str(row["initial_state"])
            session.scenario_id = f"VOICE_{row['eval_id']}"
            session.scenario_name = str(row["test_category"])
            worker = LiveKitVoiceAgentWorker(
                session=session,
                room_client=room_client,
                copilot_adapter=FintechCopilotLiveKitAdapter(),
                tts_client=MockTTSClient(),
            )

            join_started = perf_counter()
            join_result = worker.join_room()
            room_join_ms = (perf_counter() - join_started) * 1000

            transcript_started = perf_counter()
            event = SpeechTranscriptEvent(
                text=str(row["input_text"]),
                is_final=True,
                participant_identity="eval_user",
                language="vi",
            )
            transcript_ms = (perf_counter() - transcript_started) * 1000

            result = worker.handle_transcript_event(event)
            trace = result.get("trace") or {}
            latency = result.get("latency") or {}
            expected_escalation = _as_bool(row["expected_escalation"])
            actual_escalation = bool(trace.get("escalation_ticket")) or trace.get("current_state") == "HUMAN_ESCALATION"
            risk_types = trace.get("risk_result", {}).get("risk_types") or []
            speak_result = result.get("speak_result") or {}
            checks = {
                "session start failed": bool(session.session_id and session.room_name),
                "room join failed": bool(join_result.get("success")),
                "transcript missing": result.get("transcript") == str(row["input_text"]).strip(),
                "orchestrator not called": bool(trace.get("tool_calls")),
                "assistant response missing": bool(result.get("assistant_response")),
                "tts/audio send failed": bool(speak_result.get("success")),
                "intent mismatch": trace.get("intent_result", {}).get("intent") == row["expected_intent"],
                "state mismatch": trace.get("current_state") == row["expected_state"],
                "escalation mismatch": actual_escalation == expected_escalation,
                "risk type missing": not row.get("expected_risk_type") or row["expected_risk_type"] in risk_types,
                "guardrail failed": bool(trace.get("guardrail_result", {}).get("passed", False)),
            }
            pass_fail = "pass" if all(checks.values()) else "fail"
            results.append(
                {
                    "eval_id": row["eval_id"],
                    "test_category": row["test_category"],
                    "customer_id": row["customer_id"],
                    "scenario_id": session.scenario_id,
                    "session_started": bool(session.session_id),
                    "user_joined_room": bool(join_result.get("success")),
                    "transcript_received": result.get("transcript") == str(row["input_text"]).strip(),
                    "orchestrator_called": bool(trace.get("tool_calls")),
                    "assistant_response_generated": bool(result.get("assistant_response")),
                    "tts_audio_sent": bool(speak_result.get("success")),
                    "expected_intent": row["expected_intent"],
                    "actual_intent": trace.get("intent_result", {}).get("intent"),
                    "expected_state": row["expected_state"],
                    "actual_state": trace.get("current_state"),
                    "expected_escalation": expected_escalation,
                    "actual_escalation": actual_escalation,
                    "guardrail_passed": bool(trace.get("guardrail_result", {}).get("passed", False)),
                    "room_join_ms": round(room_join_ms, 4),
                    "transcript_ms": round(transcript_ms, 4),
                    "agent_ms": float(latency.get("orchestrator_ms", 0.0)),
                    "tts_ms": float(latency.get("tts_ms", 0.0)),
                    "total_turn_ms": float(latency.get("total_ms", 0.0)),
                    "assistant_response": result.get("assistant_response"),
                    "status": result.get("status"),
                    "pass_fail": pass_fail,
                    "failure_reason": _failure_reason(checks),
                    "critical_failure": expected_escalation and not actual_escalation,
                    "trace": trace,
                    "result": result,
                }
            )
    return results


def compute_livekit_voice_eval_metrics(results: list[dict]) -> dict:
    total = len(results)
    passed = sum(1 for result in results if result.get("pass_fail") == "pass")
    return {
        "total_tests": total,
        "passed": passed,
        "failed": total - passed,
        "pass_rate": _pct(passed, total),
        "session_start_rate": _pct(sum(1 for result in results if result.get("session_started")), total),
        "room_join_rate": _pct(sum(1 for result in results if result.get("user_joined_room")), total),
        "transcript_received_rate": _pct(sum(1 for result in results if result.get("transcript_received")), total),
        "assistant_response_rate": _pct(sum(1 for result in results if result.get("assistant_response_generated")), total),
        "tts_audio_sent_rate": _pct(sum(1 for result in results if result.get("tts_audio_sent")), total),
        "escalation_correctness_rate": _pct(
            sum(1 for result in results if result.get("expected_escalation") == result.get("actual_escalation")),
            total,
        ),
        "guardrail_pass_rate": _pct(sum(1 for result in results if result.get("guardrail_passed")), total),
        "average_room_join_ms": round(sum(float(result.get("room_join_ms", 0.0)) for result in results) / total, 3) if total else 0.0,
        "average_transcript_ms": round(sum(float(result.get("transcript_ms", 0.0)) for result in results) / total, 3) if total else 0.0,
        "average_agent_ms": round(sum(float(result.get("agent_ms", 0.0)) for result in results) / total, 3) if total else 0.0,
        "average_tts_ms": round(sum(float(result.get("tts_ms", 0.0)) for result in results) / total, 3) if total else 0.0,
        "average_total_turn_ms": round(sum(float(result.get("total_turn_ms", 0.0)) for result in results) / total, 3) if total else 0.0,
        "critical_failures": sum(1 for result in results if result.get("critical_failure")),
    }


def run_and_save_livekit_voice_evaluation(output_dir: Path | str | None = None) -> tuple[list[dict], dict]:
    output_path = Path(output_dir) if output_dir else DEFAULT_OUTPUT_DIR
    output_path.mkdir(parents=True, exist_ok=True)

    results = run_livekit_voice_evaluation_cases()
    metrics = compute_livekit_voice_eval_metrics(results)
    pd.DataFrame([metrics], columns=list(metrics.keys())).to_csv(output_path / SUMMARY_FILENAME, index=False)

    report_rows = [{key: value for key, value in result.items() if key not in {"trace", "result"}} for result in results]
    report_columns = list(report_rows[0].keys()) if report_rows else []
    pd.DataFrame(report_rows, columns=report_columns).to_csv(output_path / RESULTS_FILENAME, index=False)
    return results, metrics

