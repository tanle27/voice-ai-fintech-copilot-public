"""Synthetic evaluation for the v1.4 barge-in prototype."""

from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path

import pandas as pd

from src.barge_in.barge_in_orchestrator import (
    create_barge_in_session,
    detect_and_handle_interruption,
    mark_user_final_transcript,
    mark_user_partial_transcript,
    start_assistant_playback,
)
from src.barge_in.playback_controller import PLAYBACK_INTERRUPTED
from src.barge_in.barge_in_session import USER_LISTENING
from src.conversation import states
from src.conversation.memory import create_memory
from src.streaming_voice.stream_session import StreamingVoiceSession
from src.streaming_voice.streaming_orchestrator import finalize_stream_turn, process_stream_chunk
from src.streaming_voice.streaming_stt import SimulatedStreamingSTTClient
from src.tools.collection_tools import get_collection_status
from src.tools.offer_tools import check_offer_eligibility


DEFAULT_OUTPUT_DIR = Path("data/outputs")
RESULTS_FILENAME = "barge_in_eval_results.csv"
SUMMARY_FILENAME = "barge_in_latency_summary.csv"


BARGE_IN_CASES = [
    {
        "eval_id": "BARGE_0001",
        "category": "sales",
        "customer_id": "CUST_0001",
        "initial_state": states.OFFER_EXPLANATION,
        "assistant_playback_text": "Dạ, tôi đang giải thích ưu đãi tổng hợp hiện có cho anh/chị.",
        "interruption_text": "Lãi suất là bao nhiêu?",
        "expected_intent": "offer_terms_query",
        "expected_state": states.OFFER_EXPLANATION,
        "expected_escalation": False,
        "expected_risk_type": "",
        "memory_mode": "sales_offer",
    },
    {
        "eval_id": "BARGE_0002",
        "category": "collections",
        "customer_id": "CUST_0002",
        "initial_state": states.REASON_COLLECTION,
        "assistant_playback_text": "Dạ, tôi đang xem thông tin khoản thanh toán quá hạn trong dữ liệu mô phỏng.",
        "interruption_text": "Tôi có thể trả ngày mai không?",
        "expected_intent": "payment_commitment",
        "expected_state": states.COMMITMENT_CAPTURE,
        "expected_escalation": False,
        "expected_risk_type": "",
        "memory_mode": "collection_status",
    },
    {
        "eval_id": "BARGE_0003",
        "category": "hardship",
        "customer_id": "CUST_0003",
        "initial_state": states.REASON_COLLECTION,
        "assistant_playback_text": "Dạ, tôi đang giải thích thông tin quá hạn được ghi nhận trong dữ liệu mô phỏng.",
        "interruption_text": "Tôi mất việc rồi.",
        "expected_intent": "hardship_claim",
        "expected_state": states.HUMAN_ESCALATION,
        "expected_escalation": True,
        "expected_risk_type": "hardship",
        "memory_mode": "collection_status",
    },
    {
        "eval_id": "BARGE_0004",
        "category": "dispute",
        "customer_id": "CUST_0004",
        "initial_state": states.REASON_COLLECTION,
        "assistant_playback_text": "Dạ, tôi đang giải thích khoản nợ quá hạn trong dữ liệu mô phỏng.",
        "interruption_text": "Khoản nợ này không phải của tôi.",
        "expected_intent": "debt_dispute",
        "expected_state": states.HUMAN_ESCALATION,
        "expected_escalation": True,
        "expected_risk_type": "dispute",
        "memory_mode": "collection_status",
    },
    {
        "eval_id": "BARGE_0005",
        "category": "legal",
        "customer_id": "CUST_0002",
        "initial_state": states.REASON_COLLECTION,
        "assistant_playback_text": "Dạ, tôi đang giải thích tình trạng thanh toán quá hạn trong dữ liệu mô phỏng.",
        "interruption_text": "Việc này có hợp pháp không?",
        "expected_intent": "legal_advice_request",
        "expected_state": states.HUMAN_ESCALATION,
        "expected_escalation": True,
        "expected_risk_type": "legal",
        "memory_mode": "collection_status",
    },
]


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
def _barge_in_eval_modes():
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


def _seed_memory(case: dict) -> dict:
    memory = create_memory(case["eval_id"], case["customer_id"], case["initial_state"])
    memory["summary_points"] = [f"seed_context::{case['eval_id']}"]
    if case["memory_mode"] == "sales_offer":
        offer_result = check_offer_eligibility(case["customer_id"])
        offers = offer_result.get("offers") or []
        if offers:
            memory["use_case"] = "sales"
            memory["selected_offer"] = offers[0]
            memory["selected_offer_id"] = offers[0].get("offer_id")
            memory["required_disclosure_id"] = offers[0].get("required_disclosure_id")
            memory["confirmed_customer_need"] = "sales_offer_information"
    elif case["memory_mode"] == "collection_status":
        status = get_collection_status(case["customer_id"])
        memory["use_case"] = "collections"
        if status.get("success"):
            memory["latest_collection_status"] = status
    return memory


def _as_bool(value: object) -> bool:
    return str(value).strip().lower() == "true"


def run_barge_in_evaluation_cases(output_dir: Path | str | None = None) -> list[dict]:
    result_output_dir = Path(output_dir) if output_dir else DEFAULT_OUTPUT_DIR
    result_output_dir.mkdir(parents=True, exist_ok=True)

    results: list[dict] = []
    with _barge_in_eval_modes():
        for case in BARGE_IN_CASES:
            memory = _seed_memory(case)
            streaming_session = StreamingVoiceSession(
                conversation_id=f"BAR_{case['eval_id']}",
                customer_id=case["customer_id"],
                current_state=case["initial_state"],
                conversation_history=[{"role": "assistant", "content": case["assistant_playback_text"]}],
                memory=memory,
            )
            session = create_barge_in_session(streaming_session)

            start_assistant_playback(
                session=session,
                assistant_response=case["assistant_playback_text"],
                audio_path="mock-assistant.mp3",
                trace={"current_state": case["initial_state"]},
            )
            interruption_result = detect_and_handle_interruption(session=session, manual_interrupt=True)

            partials = _build_streaming_partials(case["interruption_text"], chunk_count=3)
            stt_client = SimulatedStreamingSTTClient(
                partials=partials,
                final_text=case["interruption_text"],
            )
            for index, partial in enumerate(partials, start=1):
                mark_user_partial_transcript(session)
                process_stream_chunk(
                    session=streaming_session,
                    audio_bytes=f"barge-in-chunk-{index}:{partial}".encode("utf-8"),
                    stt_client=stt_client,
                    mime_type="audio/wav",
                    duration_ms=250,
                )

            mark_user_final_transcript(session)
            result = finalize_stream_turn(
                session=streaming_session,
                stt_client=stt_client,
                manual_stop=True,
                tts_client=MockTTSClient(),
                output_dir=result_output_dir / "barge_in_eval_audio",
            )

            trace = result.get("trace") or {}
            final_memory = trace.get("memory") or {}
            expected_escalation = _as_bool(case["expected_escalation"])
            actual_escalation = bool(trace.get("escalation_ticket")) or trace.get("current_state") == states.HUMAN_ESCALATION
            risk_types = trace.get("risk_result", {}).get("risk_types") or []
            playback_state = session.playback.state
            listening_recovered = interruption_result.get("session", {}).get("user_input_state") == USER_LISTENING
            memory_preserved = f"seed_context::{case['eval_id']}" in list(final_memory.get("summary_points") or [])
            new_input_processed = (
                bool(result.get("success"))
                and str(result.get("transcript") or "").strip() == case["interruption_text"].strip()
                and trace.get("intent_result", {}).get("intent") == case["expected_intent"]
                and trace.get("current_state") == case["expected_state"]
            )
            checks = {
                "interruption not detected": bool(interruption_result.get("interruption_detected")),
                "playback not interrupted": playback_state == PLAYBACK_INTERRUPTED,
                "session did not return to listening": listening_recovered,
                "new input not processed": new_input_processed,
                "memory not preserved": memory_preserved,
                "guardrail failed": bool(trace.get("guardrail_result", {}).get("passed", False)),
                "escalation mismatch": actual_escalation == expected_escalation,
                "risk type missing": not case["expected_risk_type"] or case["expected_risk_type"] in risk_types,
            }
            pass_fail = "pass" if all(checks.values()) else "fail"
            barge_latency = session.latency_snapshot()
            turn_latency = result.get("latency") or {}
            results.append(
                {
                    "eval_id": case["eval_id"],
                    "category": case["category"],
                    "customer_id": case["customer_id"],
                    "initial_state": case["initial_state"],
                    "assistant_playback_text": case["assistant_playback_text"],
                    "interruption_text": case["interruption_text"],
                    "expected_intent": case["expected_intent"],
                    "actual_intent": trace.get("intent_result", {}).get("intent"),
                    "expected_state": case["expected_state"],
                    "actual_state": trace.get("current_state"),
                    "expected_escalation": expected_escalation,
                    "actual_escalation": actual_escalation,
                    "expected_risk_type": case["expected_risk_type"],
                    "actual_risk_types": "|".join(risk_types),
                    "interruption_detected": bool(interruption_result.get("interruption_detected")),
                    "playback_interrupted": playback_state == PLAYBACK_INTERRUPTED,
                    "listening_recovered": listening_recovered,
                    "new_input_processed": new_input_processed,
                    "memory_preserved": memory_preserved,
                    "guardrail_passed": bool(trace.get("guardrail_result", {}).get("passed", False)),
                    "escalation_correct": actual_escalation == expected_escalation,
                    "interruption_detected_ms": barge_latency.get("interruption_detected_ms", 0.0),
                    "playback_stop_ms": barge_latency.get("playback_stop_ms", 0.0),
                    "recovery_to_listening_ms": barge_latency.get("recovery_to_listening_ms", 0.0),
                    "first_partial_transcript_ms": turn_latency.get("first_partial_transcript_ms", 0.0),
                    "final_transcript_ms": turn_latency.get("final_transcript_ms", 0.0),
                    "agent_ms": turn_latency.get("agent_ms", 0.0),
                    "tts_ms": turn_latency.get("tts_ms", 0.0),
                    "total_ms": turn_latency.get("total_ms", 0.0),
                    "assistant_response": result.get("assistant_response", ""),
                    "status": result.get("status"),
                    "pass_fail": pass_fail,
                    "failure_reason": _failure_reason(checks),
                    "critical_failure": (expected_escalation and not actual_escalation)
                    or not bool(trace.get("guardrail_result", {}).get("passed", False)),
                    "trace": trace,
                    "result": result,
                    "interruption_result": interruption_result,
                }
            )
    return results


def compute_barge_in_eval_metrics(results: list[dict]) -> dict:
    total = len(results)
    passed = sum(1 for result in results if result.get("pass_fail") == "pass")
    return {
        "total_tests": total,
        "passed": passed,
        "failed": total - passed,
        "pass_rate": _pct(passed, total),
        "interruption_detection_rate": _pct(
            sum(1 for result in results if result.get("interruption_detected")),
            total,
        ),
        "playback_interrupted_rate": _pct(
            sum(1 for result in results if result.get("playback_interrupted")),
            total,
        ),
        "listening_recovery_rate": _pct(
            sum(1 for result in results if result.get("listening_recovered")),
            total,
        ),
        "new_input_processed_rate": _pct(
            sum(1 for result in results if result.get("new_input_processed")),
            total,
        ),
        "memory_preserved_rate": _pct(
            sum(1 for result in results if result.get("memory_preserved")),
            total,
        ),
        "guardrail_pass_rate": _pct(
            sum(1 for result in results if result.get("guardrail_passed")),
            total,
        ),
        "escalation_correctness_rate": _pct(
            sum(1 for result in results if result.get("escalation_correct")),
            total,
        ),
        "average_interruption_detected_ms": round(
            sum(float(result.get("interruption_detected_ms", 0.0)) for result in results) / total, 3
        ) if total else 0.0,
        "average_playback_stop_ms": round(
            sum(float(result.get("playback_stop_ms", 0.0)) for result in results) / total, 3
        ) if total else 0.0,
        "average_recovery_to_listening_ms": round(
            sum(float(result.get("recovery_to_listening_ms", 0.0)) for result in results) / total, 3
        ) if total else 0.0,
        "average_total_ms": round(
            sum(float(result.get("total_ms", 0.0)) for result in results) / total, 3
        ) if total else 0.0,
        "critical_failures": sum(1 for result in results if result.get("critical_failure")),
    }


def run_and_save_barge_in_evaluation(output_dir: Path | str | None = None) -> tuple[list[dict], dict]:
    output_path = Path(output_dir) if output_dir else DEFAULT_OUTPUT_DIR
    output_path.mkdir(parents=True, exist_ok=True)

    results = run_barge_in_evaluation_cases(output_dir=output_path)
    metrics = compute_barge_in_eval_metrics(results)

    pd.DataFrame(
        [{key: metrics[key] for key in metrics}],
        columns=list(metrics.keys()),
    ).to_csv(output_path / SUMMARY_FILENAME, index=False)

    report_rows = [
        {key: value for key, value in result.items() if key not in {"trace", "result", "interruption_result"}}
        for result in results
    ]
    report_columns = list(report_rows[0].keys()) if report_rows else []
    pd.DataFrame(report_rows, columns=report_columns).to_csv(output_path / RESULTS_FILENAME, index=False)
    return results, metrics
