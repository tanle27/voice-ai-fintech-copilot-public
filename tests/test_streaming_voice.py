from src.conversation import states
from src.streaming_voice.partial_transcript import PartialTranscriptBuffer
from src.streaming_voice.stream_session import STREAMING_LATENCY_FIELDS, StreamingVoiceSession
from src.streaming_voice.streaming_orchestrator import (
    finalize_stream_turn,
    process_stream_chunk,
    request_stream_manual_stop,
)
from src.streaming_voice.streaming_stt import SimulatedStreamingSTTClient
from src.streaming_voice.turn_detector import StreamingTurnDetector


class FakeTTSClient:
    def __init__(self) -> None:
        self.text = ""

    def synthesize(self, text: str) -> dict:
        self.text = text
        return {
            "success": True,
            "provider": "fake",
            "model": "fake-tts",
            "voice": "fake",
            "response_format": "mp3",
            "audio_bytes": b"fake-audio",
        }


def test_partial_transcript_buffer_tracks_partial_and_final_events() -> None:
    buffer = PartialTranscriptBuffer()

    partial = buffer.add_partial("Cho tôi biết", latency_ms=12.3)
    final = buffer.confirm_final("Cho tôi biết thêm về lãi suất.", latency_ms=44.5)

    assert partial.is_final is False
    assert final.is_final is True
    assert buffer.current_text() == "Cho tôi biết thêm về lãi suất."
    assert buffer.first_partial_latency_ms() == 12.3
    assert buffer.snapshot()["event_count"] == 2


def test_streaming_turn_detector_waits_until_manual_stop_or_silence() -> None:
    detector = StreamingTurnDetector(silence_threshold_ms=700, enable_silence_detection=True)

    empty = detector.evaluate(chunk_count=0)
    waiting = detector.evaluate(chunk_count=1, has_partial_transcript=True, silence_ms=200)
    silence = detector.evaluate(chunk_count=1, has_partial_transcript=True, silence_ms=900)
    manual = detector.evaluate(chunk_count=1, has_partial_transcript=True, manual_stop=True)

    assert empty.reason == "no_audio"
    assert waiting.reason == "waiting_for_more_audio"
    assert silence.should_finalize is True
    assert silence.reason == "silence_threshold"
    assert manual.should_finalize is True
    assert manual.reason == "manual_stop"


def test_process_stream_chunk_emits_partial_without_calling_copilot() -> None:
    session = StreamingVoiceSession(conversation_id="CONV_ST", customer_id="CUST_0001")
    stt_client = SimulatedStreamingSTTClient(
        partials=["Cho tôi", "Cho tôi biết thêm"],
        final_text="Cho tôi biết thêm về lãi suất.",
    )

    first = process_stream_chunk(session=session, audio_bytes=b"audio-1", stt_client=stt_client)
    second = process_stream_chunk(session=session, audio_bytes=b"audio-2", stt_client=stt_client)

    assert first["success"] is True
    assert first["status"] == "partial_transcript"
    assert first["partial_transcript"] == "Cho tôi"
    assert second["partial_transcript"] == "Cho tôi biết thêm"
    assert session.current_state == states.START
    assert session.conversation_history == []
    assert session.latency["first_partial_transcript_ms"] >= 0


def test_finalize_stream_turn_calls_copilot_only_after_final_transcript(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("TTS_PROVIDER", "openai")
    session = StreamingVoiceSession(
        conversation_id="CONV_ST_FINAL",
        customer_id="CUST_0001",
        current_state=states.START,
    )
    stt_client = SimulatedStreamingSTTClient(
        partials=["Cho tôi", "Cho tôi biết thêm"],
        final_text="Cho tôi biết thêm về lãi suất.",
    )
    tts_client = FakeTTSClient()
    calls = []

    process_stream_chunk(session=session, audio_bytes=b"audio-1", stt_client=stt_client)
    process_stream_chunk(session=session, audio_bytes=b"audio-2", stt_client=stt_client)

    def fake_copilot(**kwargs) -> dict:
        calls.append(kwargs)
        assert kwargs["user_message"] == "Cho tôi biết thêm về lãi suất."
        assert kwargs["current_state"] == states.START
        return {
            "assistant_response": "Template response.",
            "current_state": states.OFFER_EXPLANATION,
            "risk_result": {"risk_detected": False, "risk_types": []},
            "intent_result": {"intent": "offer_terms_query"},
            "tool_results": {},
            "guardrail_result": {"passed": True},
            "memory": {"conversation_id": "CONV_ST_FINAL", "customer_id": "CUST_0001"},
        }

    result = finalize_stream_turn(
        session=session,
        stt_client=stt_client,
        manual_stop=True,
        tts_client=tts_client,
        copilot_fn=fake_copilot,
        output_dir=tmp_path,
    )

    assert result["success"] is True
    assert result["status"] == "completed"
    assert result["transcript"] == "Cho tôi biết thêm về lãi suất."
    assert result["current_state"] == states.OFFER_EXPLANATION
    assert len(calls) == 1
    assert result["final_transcript_event"]["is_final"] is True
    assert len(result["partial_transcripts"]) == 3
    assert set(result["latency"]) == set(STREAMING_LATENCY_FIELDS)
    assert result["latency"]["first_partial_transcript_ms"] >= 0
    assert result["latency"]["final_transcript_ms"] >= result["latency"]["first_partial_transcript_ms"]
    assert result["latency"]["agent_ms"] >= 0
    assert result["latency"]["tts_ms"] >= 0
    assert session.current_state == states.OFFER_EXPLANATION
    assert len(session.conversation_history) == 2
    assert tts_client.text == result["assistant_response"]


def test_finalize_stream_turn_waits_without_turn_end(tmp_path) -> None:
    session = StreamingVoiceSession(conversation_id="CONV_ST_WAIT", customer_id="CUST_0001")
    stt_client = SimulatedStreamingSTTClient(partials=["Tôi muốn"], final_text="Tôi muốn gặp nhân viên.")

    process_stream_chunk(session=session, audio_bytes=b"audio", stt_client=stt_client)
    result = finalize_stream_turn(session=session, stt_client=stt_client, output_dir=tmp_path)

    assert result["success"] is False
    assert result["status"] == "waiting"
    assert result["error_code"] == "STREAM_TURN_NOT_FINALIZED"
    assert session.conversation_history == []


def test_request_stream_manual_stop_marks_session() -> None:
    session = StreamingVoiceSession(conversation_id="CONV_ST_STOP", customer_id="CUST_0001")
    session.add_audio_chunk(b"audio")

    result = request_stream_manual_stop(session)

    assert session.manual_stop_requested is True
    assert session.status == "finalizing"
    assert result.should_finalize is True
    assert result.reason == "manual_stop"
