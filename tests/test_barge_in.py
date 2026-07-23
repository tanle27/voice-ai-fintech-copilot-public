from src.barge_in.barge_in_session import (
    USER_FINAL_TRANSCRIPT,
    USER_LISTENING,
    USER_PARTIAL_TRANSCRIPT,
    BargeInSession,
)
from src.barge_in.interruption_detector import InterruptionDetector
from src.barge_in.playback_controller import (
    PLAYBACK_INTERRUPTED,
    PLAYBACK_SPEAKING,
    PlaybackController,
)
from src.barge_in.barge_in_orchestrator import (
    create_barge_in_session,
    detect_and_handle_interruption,
    mark_user_final_transcript,
    mark_user_partial_transcript,
    placeholder_vad_interruption,
    start_assistant_playback,
)
from src.conversation import states
from src.streaming_voice.stream_session import StreamingVoiceSession


def _streaming_session() -> StreamingVoiceSession:
    return StreamingVoiceSession(
        conversation_id="CONV_BARGE",
        customer_id="CUST_0001",
        current_state=states.START,
        memory={"conversation_id": "CONV_BARGE", "customer_id": "CUST_0001"},
    )


def test_playback_controller_tracks_speaking_and_interrupted_states() -> None:
    controller = PlaybackController()

    speaking = controller.start(response_text="Dạ, tôi có thể hỗ trợ.", audio_path="assistant.mp3")
    interrupted = controller.stop(reason="interrupted")

    assert speaking["state"] == PLAYBACK_SPEAKING
    assert interrupted["state"] == PLAYBACK_INTERRUPTED
    assert interrupted["interrupted"] is True
    assert interrupted["response_text"] == "Dạ, tôi có thể hỗ trợ."


def test_interruption_detector_supports_manual_and_vad_placeholder() -> None:
    detector = InterruptionDetector()
    no_playback = detector.detect(manual_interrupt=True, assistant_speaking=False)
    manual = detector.detect(manual_interrupt=True, assistant_speaking=True)
    vad_disabled = detector.detect(vad_score=0.9, assistant_speaking=True)
    vad_detector = InterruptionDetector(vad_enabled=True, vad_threshold=0.7)
    vad_hit = vad_detector.detect(vad_score=0.8, assistant_speaking=True)

    assert no_playback.detected is False
    assert no_playback.reason == "assistant_not_speaking"
    assert manual.detected is True
    assert manual.reason == "manual_interrupt"
    assert vad_disabled.detected is False
    assert vad_disabled.reason == "vad_not_enabled"
    assert vad_hit.detected is True
    assert vad_hit.reason == "vad_threshold_met"


def test_manual_interruption_stops_playback_and_preserves_memory() -> None:
    streaming_session = _streaming_session()
    session = create_barge_in_session(streaming_session)

    start_assistant_playback(
        session=session,
        assistant_response="Dạ, tôi sẽ kiểm tra thông tin tổng hợp.",
        audio_path="assistant.mp3",
        trace={"current_state": states.NEEDS_DISCOVERY},
    )
    result = detect_and_handle_interruption(session=session, manual_interrupt=True)

    assert result["status"] == "interrupted"
    assert result["interruption_detected"] is True
    assert session.playback.state == PLAYBACK_INTERRUPTED
    assert session.interrupted_response["interrupted"] is True
    assert session.user_input_state == USER_LISTENING
    assert session.memory == {"conversation_id": "CONV_BARGE", "customer_id": "CUST_0001"}
    assert session.latency["interruption_detected_ms"] >= 0
    assert session.latency["playback_stop_ms"] >= 0
    assert session.latency["recovery_to_listening_ms"] >= 0


def test_no_interruption_when_assistant_is_not_speaking() -> None:
    session = create_barge_in_session(_streaming_session())

    result = detect_and_handle_interruption(session=session, manual_interrupt=True)

    assert result["status"] == "no_interruption"
    assert result["interruption_detected"] is False
    assert session.interruption_events == []


def test_user_input_state_transitions_are_explicit() -> None:
    session = BargeInSession(streaming_session=_streaming_session())

    partial = mark_user_partial_transcript(session)
    final = mark_user_final_transcript(session)

    assert partial["status"] == USER_PARTIAL_TRANSCRIPT
    assert final["status"] == USER_FINAL_TRANSCRIPT
    assert session.user_input_state == USER_FINAL_TRANSCRIPT


def test_vad_placeholder_can_interrupt_when_enabled() -> None:
    session = create_barge_in_session(_streaming_session())
    start_assistant_playback(session=session, assistant_response="Dạ, tôi đang trả lời.")

    result = placeholder_vad_interruption(session=session, vad_score=0.9, threshold=0.7)

    assert result["status"] == "interrupted"
    assert result["detection"]["source"] == "vad_placeholder"
    assert session.playback.state == PLAYBACK_INTERRUPTED
