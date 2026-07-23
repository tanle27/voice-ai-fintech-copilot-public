"""Near-real-time voice prototype over the existing governed copilot."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from src.conversation.orchestrator import handle_user_message
from src.realtime_voice.latency_tracker import LatencyTracker, empty_latency
from src.realtime_voice.session import RealtimeVoiceSession
from src.realtime_voice.turn_detector import TurnDetector, TurnDetectionResult
from src.voice.audio_io import DEFAULT_VOICE_OUTPUT_DIR, audio_bytes_to_base64, save_audio_bytes, save_tts_audio
from src.voice.stt import transcribe_audio
from src.voice.tts import synthesize_speech, tts_config
from src.voice.voice_orchestrator import vietnamese_response_from_trace


def add_audio_chunk(
    session: RealtimeVoiceSession,
    audio_bytes: bytes,
    *,
    mime_type: str = "audio/wav",
) -> dict:
    return session.add_audio_chunk(audio_bytes, mime_type=mime_type)


def request_manual_stop(session: RealtimeVoiceSession) -> TurnDetectionResult:
    session.request_manual_stop()
    return TurnDetector().evaluate(has_audio=session.chunk_buffer.has_audio(), manual_stop=True)


def finalize_realtime_turn(
    *,
    session: RealtimeVoiceSession,
    detector: TurnDetector | None = None,
    manual_stop: bool = False,
    silence_ms: int | None = None,
    stt_client: Any | None = None,
    tts_client: Any | None = None,
    llm_client: Any | None = None,
    rag_query_fn: Callable[..., list[dict]] | None = None,
    copilot_fn: Callable[..., dict] = handle_user_message,
    output_dir: Path | str = DEFAULT_VOICE_OUTPUT_DIR,
) -> dict:
    active_detector = detector or TurnDetector()
    turn_result = active_detector.evaluate(
        has_audio=session.chunk_buffer.has_audio(),
        manual_stop=manual_stop or session.manual_stop_requested,
        silence_ms=silence_ms,
    )
    if not turn_result.should_finalize:
        result = {
            "success": False,
            "status": "waiting",
            "error_code": "TURN_NOT_FINALIZED",
            "turn_detection": _turn_detection_dict(turn_result),
            "session": session.snapshot(),
            "latency": empty_latency(),
        }
        session.latest_result = result
        return result

    tracker = LatencyTracker()
    audio_bytes = session.chunk_buffer.combined_audio()
    input_audio_path = None
    input_extension = _audio_extension_for_mime(session.chunk_buffer.latest_mime_type())
    with tracker.stage("audio_capture_ms"):
        input_audio_path = save_audio_bytes(
            audio_bytes,
            filename=f"{session.session_id}_turn{input_extension}",
            output_dir=output_dir,
        )

    with tracker.stage("stt_ms"):
        stt_result = transcribe_audio(input_audio_path, client=stt_client)
    if not stt_result.get("success"):
        result = _failed_result(
            session=session,
            error_code="STT_FAILED",
            turn_result=turn_result,
            tracker=tracker,
            input_audio_path=input_audio_path,
            stt_result=stt_result,
        )
        session.apply_turn_result(result)
        session.chunk_buffer.clear()
        return result

    transcript = str(stt_result.get("transcript") or "").strip()
    with tracker.stage("agent_ms"):
        trace = copilot_fn(
            conversation_id=session.conversation_id,
            customer_id=session.customer_id,
            user_message=transcript,
            current_state=session.current_state,
            conversation_history=session.conversation_history,
            memory=session.memory,
            llm_client=llm_client,
            rag_query_fn=rag_query_fn,
        )

    vietnamese_response = vietnamese_response_from_trace(trace)
    with tracker.stage("tts_ms"):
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

    latency = tracker.finish()
    result = {
        "success": bool(tts_result.get("success")),
        "status": "completed" if tts_result.get("success") else "tts_failed",
        "session_id": session.session_id,
        "conversation_id": session.conversation_id,
        "customer_id": session.customer_id,
        "current_state": trace.get("current_state"),
        "input_audio_path": str(input_audio_path),
        "transcript": transcript,
        "text_response": vietnamese_response,
        "assistant_response": vietnamese_response,
        "output_audio_path": str(output_audio_path) if output_audio_path else None,
        "output_audio_base64": output_audio_base64,
        "turn_detection": _turn_detection_dict(turn_result),
        "latency": latency,
        "stt_result": stt_result,
        "tts_result": {key: value for key, value in tts_result.items() if key != "audio_bytes"},
        "trace": trace,
        "memory": trace.get("memory"),
    }
    session.apply_turn_result(result)
    session.chunk_buffer.clear()
    return result


def _failed_result(
    *,
    session: RealtimeVoiceSession,
    error_code: str,
    turn_result: TurnDetectionResult,
    tracker: LatencyTracker,
    input_audio_path: Path,
    stt_result: dict,
) -> dict:
    return {
        "success": False,
        "status": "failed",
        "error_code": error_code,
        "session_id": session.session_id,
        "conversation_id": session.conversation_id,
        "customer_id": session.customer_id,
        "current_state": session.current_state,
        "input_audio_path": str(input_audio_path),
        "transcript": "",
        "assistant_response": "",
        "text_response": "",
        "turn_detection": _turn_detection_dict(turn_result),
        "latency": tracker.finish(),
        "stt_result": stt_result,
        "tts_result": {},
        "trace": {},
        "memory": session.memory,
    }


def _turn_detection_dict(result: TurnDetectionResult) -> dict:
    return {
        "should_finalize": result.should_finalize,
        "reason": result.reason,
        "manual_stop": result.manual_stop,
        "silence_ms": result.silence_ms,
        "silence_threshold_ms": result.silence_threshold_ms,
    }


def _audio_extension_for_mime(mime_type: str | None) -> str:
    normalized = str(mime_type or "audio/wav").strip().lower()
    mime_map = {
        "audio/wav": ".wav",
        "audio/wave": ".wav",
        "audio/x-wav": ".wav",
        "audio/mpeg": ".mp3",
        "audio/mp3": ".mp3",
        "audio/mp4": ".m4a",
        "audio/x-m4a": ".m4a",
        "audio/aac": ".aac",
        "audio/webm": ".webm",
        "audio/ogg": ".ogg",
        "video/webm": ".webm",
    }
    return mime_map.get(normalized, ".wav")
