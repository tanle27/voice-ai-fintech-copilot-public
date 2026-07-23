"""Streaming STT orchestration over the existing governed copilot."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from time import perf_counter
from typing import Any, Callable

from src.conversation.orchestrator import handle_user_message
from src.streaming_voice.stream_session import STREAMING_LATENCY_FIELDS, StreamingVoiceSession
from src.streaming_voice.streaming_stt import finalize_stream_transcript, transcribe_stream_chunk
from src.streaming_voice.turn_detector import StreamingTurnDetector, StreamingTurnDetectionResult
from src.voice.audio_io import DEFAULT_VOICE_OUTPUT_DIR, audio_bytes_to_base64, save_tts_audio
from src.voice.tts import synthesize_speech, tts_config
from src.voice.voice_orchestrator import vietnamese_response_from_trace


def add_stream_audio_chunk(
    session: StreamingVoiceSession,
    audio_bytes: bytes,
    *,
    mime_type: str = "audio/wav",
    duration_ms: int = 0,
) -> dict:
    chunk = session.add_audio_chunk(
        audio_bytes,
        mime_type=mime_type,
        duration_ms=duration_ms,
    )
    return chunk.snapshot()


def process_stream_chunk(
    *,
    session: StreamingVoiceSession,
    audio_bytes: bytes,
    stt_client: Any,
    mime_type: str = "audio/wav",
    duration_ms: int = 0,
) -> dict:
    chunk = session.add_audio_chunk(
        audio_bytes,
        mime_type=mime_type,
        duration_ms=duration_ms,
    )
    stt_event = transcribe_stream_chunk(chunk, stt_client)
    if not stt_event.get("success"):
        result = {
            "success": False,
            "status": "streaming_stt_failed",
            "error_code": stt_event.get("error_code", "STREAMING_STT_FAILED"),
            "stt_event": stt_event,
            "session": session.snapshot(),
        }
        session.latest_result = result
        return result

    partial_event = session.add_partial_transcript(
        str(stt_event.get("text") or ""),
        confidence=stt_event.get("confidence"),
    )
    return {
        "success": True,
        "status": "partial_transcript",
        "session_id": session.session_id,
        "chunk": chunk.snapshot(),
        "partial_event": partial_event,
        "partial_transcript": partial_event["text"],
        "is_final": False,
        "stt_event": stt_event,
        "latency": session.latency_snapshot(),
    }


def request_stream_manual_stop(session: StreamingVoiceSession) -> StreamingTurnDetectionResult:
    session.request_manual_stop()
    return StreamingTurnDetector().evaluate(
        chunk_count=session.chunk_count(),
        has_partial_transcript=bool(session.transcript_buffer.current_text()),
        manual_stop=True,
    )


def finalize_stream_turn(
    *,
    session: StreamingVoiceSession,
    stt_client: Any,
    detector: StreamingTurnDetector | None = None,
    manual_stop: bool = False,
    silence_ms: int | None = None,
    tts_client: Any | None = None,
    llm_client: Any | None = None,
    rag_query_fn: Callable[..., list[dict]] | None = None,
    copilot_fn: Callable[..., dict] = handle_user_message,
    output_dir: Path | str = DEFAULT_VOICE_OUTPUT_DIR,
) -> dict:
    active_detector = detector or StreamingTurnDetector()
    detection = active_detector.evaluate(
        chunk_count=session.chunk_count(),
        has_partial_transcript=bool(session.transcript_buffer.current_text()),
        manual_stop=manual_stop or session.manual_stop_requested,
        silence_ms=silence_ms,
    )
    if not detection.should_finalize:
        result = {
            "success": False,
            "status": "waiting",
            "error_code": "STREAM_TURN_NOT_FINALIZED",
            "turn_detection": detection.snapshot(),
            "session": session.snapshot(),
            "latency": empty_streaming_latency(),
        }
        session.latest_result = result
        return result

    final_stt = finalize_stream_transcript(stt_client)
    if not final_stt.get("success"):
        result = _failed_result(
            session=session,
            status="failed",
            error_code=final_stt.get("error_code", "STREAMING_STT_FINALIZE_FAILED"),
            detection=detection,
            stt_result=final_stt,
        )
        session.apply_turn_result(result)
        return result

    final_text = str(final_stt.get("text") or session.transcript_buffer.current_text()).strip()
    final_event = session.confirm_final_transcript(
        final_text,
        confidence=final_stt.get("confidence"),
    )
    if not final_text:
        result = _failed_result(
            session=session,
            status="failed",
            error_code="EMPTY_FINAL_TRANSCRIPT",
            detection=detection,
            stt_result=final_stt,
        )
        session.apply_turn_result(result)
        return result

    with _latency_stage(session, "agent_ms"):
        trace = copilot_fn(
            conversation_id=session.conversation_id,
            customer_id=session.customer_id,
            user_message=final_text,
            current_state=session.current_state,
            conversation_history=session.conversation_history,
            memory=session.memory,
            llm_client=llm_client,
            rag_query_fn=rag_query_fn,
        )

    vietnamese_response = vietnamese_response_from_trace(trace)
    with _latency_stage(session, "tts_ms"):
        tts_result = synthesize_speech(vietnamese_response, client=tts_client)

    output_audio_path = None
    output_audio_base64 = ""
    if tts_result.get("success"):
        response_format = tts_result.get("response_format") or tts_config().get("response_format", "mp3")
        output_audio_path = save_tts_audio(
            tts_result["audio_bytes"],
            conversation_id=session.conversation_id,
            output_dir=output_dir,
            extension=response_format,
        )
        output_audio_base64 = audio_bytes_to_base64(tts_result["audio_bytes"])

    result = {
        "success": bool(tts_result.get("success")),
        "status": "completed" if tts_result.get("success") else "tts_failed",
        "session_id": session.session_id,
        "conversation_id": session.conversation_id,
        "customer_id": session.customer_id,
        "current_state": trace.get("current_state"),
        "transcript": final_text,
        "final_transcript_event": final_event,
        "partial_transcripts": session.transcript_buffer.snapshot()["events"],
        "text_response": vietnamese_response,
        "assistant_response": vietnamese_response,
        "output_audio_path": str(output_audio_path) if output_audio_path else None,
        "output_audio_base64": output_audio_base64,
        "turn_detection": detection.snapshot(),
        "latency": session.finish_latency(),
        "stt_result": final_stt,
        "tts_result": {key: value for key, value in tts_result.items() if key != "audio_bytes"},
        "trace": trace,
        "memory": trace.get("memory"),
    }
    session.apply_turn_result(result)
    return result


def empty_streaming_latency() -> dict:
    return {field_name: 0.0 for field_name in STREAMING_LATENCY_FIELDS}


@contextmanager
def _latency_stage(session: StreamingVoiceSession, field_name: str):
    started_at = perf_counter()
    try:
        yield
    finally:
        session.record_latency(field_name, (perf_counter() - started_at) * 1000)


def _failed_result(
    *,
    session: StreamingVoiceSession,
    status: str,
    error_code: str,
    detection: StreamingTurnDetectionResult,
    stt_result: dict,
) -> dict:
    return {
        "success": False,
        "status": status,
        "error_code": error_code,
        "session_id": session.session_id,
        "conversation_id": session.conversation_id,
        "customer_id": session.customer_id,
        "current_state": session.current_state,
        "transcript": session.transcript_buffer.current_text(),
        "assistant_response": "",
        "text_response": "",
        "turn_detection": detection.snapshot(),
        "latency": session.finish_latency(),
        "stt_result": stt_result,
        "tts_result": {},
        "trace": {},
        "memory": session.memory,
    }
