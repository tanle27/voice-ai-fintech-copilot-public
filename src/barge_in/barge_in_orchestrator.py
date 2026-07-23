"""Barge-in orchestration helpers layered over streaming voice sessions."""

from __future__ import annotations

from typing import Any

from src.barge_in.barge_in_session import BargeInSession
from src.barge_in.interruption_detector import InterruptionDetector
from src.streaming_voice.stream_session import StreamingVoiceSession


def create_barge_in_session(streaming_session: StreamingVoiceSession) -> BargeInSession:
    return BargeInSession(streaming_session=streaming_session)


def start_assistant_playback(
    *,
    session: BargeInSession,
    assistant_response: str,
    audio_path: str | None = None,
    trace: dict | None = None,
) -> dict:
    playback = session.start_assistant_playback(
        response_text=assistant_response,
        audio_path=audio_path,
        source_trace=trace,
    )
    return {
        "success": True,
        "status": "assistant_speaking",
        "playback": playback,
        "session": session.snapshot(),
    }


def detect_and_handle_interruption(
    *,
    session: BargeInSession,
    detector: InterruptionDetector | None = None,
    manual_interrupt: bool = False,
    vad_score: float | None = None,
) -> dict:
    active_detector = detector or InterruptionDetector()
    detection = active_detector.detect(
        manual_interrupt=manual_interrupt,
        vad_score=vad_score,
        assistant_speaking=session.playback.can_interrupt(),
    )
    if not detection.detected:
        return {
            "success": True,
            "status": "no_interruption",
            "interruption_detected": False,
            "detection": detection.snapshot(),
            "session": session.snapshot(),
        }

    event = session.mark_interrupted(detection.snapshot())
    return {
        "success": True,
        "status": "interrupted",
        "interruption_detected": True,
        "detection": detection.snapshot(),
        "interruption_event": event,
        "session": session.snapshot(),
    }


def mark_user_partial_transcript(session: BargeInSession) -> dict:
    session.mark_partial_transcript()
    return {
        "success": True,
        "status": "partial_transcript",
        "session": session.snapshot(),
    }


def mark_user_final_transcript(session: BargeInSession) -> dict:
    session.mark_final_transcript()
    return {
        "success": True,
        "status": "final_transcript",
        "session": session.snapshot(),
    }


def placeholder_vad_interruption(
    *,
    session: BargeInSession,
    vad_score: float,
    threshold: float = 0.7,
) -> dict:
    detector = InterruptionDetector(vad_enabled=True, vad_threshold=threshold)
    return detect_and_handle_interruption(
        session=session,
        detector=detector,
        vad_score=vad_score,
    )
