from pathlib import Path

from src.conversation import states
from src.realtime_voice.chunk_buffer import ChunkBuffer
from src.realtime_voice.latency_tracker import LATENCY_FIELDS, LatencyTracker
from src.realtime_voice.realtime_orchestrator import (
    add_audio_chunk,
    finalize_realtime_turn,
    request_manual_stop,
)
from src.realtime_voice.session import RealtimeVoiceSession
from src.realtime_voice.turn_detector import TurnDetector


class FakeSTTClient:
    def __init__(self, transcript: str = "Tôi muốn gặp nhân viên hỗ trợ.") -> None:
        self.transcript = transcript
        self.audio_path = None

    def transcribe(self, audio_path: Path | str) -> dict:
        self.audio_path = Path(audio_path)
        return {
            "success": True,
            "provider": "fake",
            "model": "fake-stt",
            "language": "vi",
            "transcript": self.transcript,
        }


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


def test_chunk_buffer_combines_audio_and_tracks_metadata() -> None:
    buffer = ChunkBuffer()

    first = buffer.add_chunk(b"abc", mime_type="audio/webm")
    second = buffer.add_chunk(b"def", mime_type="audio/webm")

    assert first.sequence_id == 1
    assert second.sequence_id == 2
    assert buffer.has_audio() is True
    assert buffer.combined_audio() == b"abcdef"
    assert buffer.byte_count() == 6
    assert buffer.snapshot()["chunk_count"] == 2


def test_turn_detector_supports_manual_stop_and_silence_placeholder() -> None:
    detector = TurnDetector(silence_threshold_ms=800, enable_silence_detection=True)

    waiting = detector.evaluate(has_audio=True, silence_ms=200)
    silence = detector.evaluate(has_audio=True, silence_ms=900)
    manual = detector.evaluate(has_audio=True, manual_stop=True)
    empty = detector.evaluate(has_audio=False, manual_stop=True)

    assert waiting.should_finalize is False
    assert waiting.reason == "waiting_for_more_audio"
    assert silence.should_finalize is True
    assert silence.reason == "silence_threshold"
    assert manual.should_finalize is True
    assert manual.reason == "manual_stop"
    assert empty.should_finalize is False
    assert empty.reason == "no_audio"


def test_realtime_session_tracks_streaming_state() -> None:
    session = RealtimeVoiceSession(conversation_id="CONV_RT", customer_id="CUST_0001")

    chunk = add_audio_chunk(session, b"voice")
    turn = request_manual_stop(session)

    assert chunk["sequence_id"] == 1
    assert session.status == "finalizing"
    assert session.manual_stop_requested is True
    assert turn.should_finalize is True
    assert session.snapshot()["chunk_buffer"]["byte_count"] == 5


def test_latency_tracker_records_required_fields() -> None:
    tracker = LatencyTracker()
    tracker.record("audio_capture_ms", 12.3456)
    with tracker.stage("stt_ms"):
        pass

    snapshot = tracker.finish()

    assert set(snapshot) == set(LATENCY_FIELDS)
    assert snapshot["audio_capture_ms"] == 12.346
    assert snapshot["stt_ms"] >= 0
    assert snapshot["total_ms"] >= 0


def test_finalize_realtime_turn_uses_existing_copilot_and_voice_wrappers(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("STT_PROVIDER", "openai")
    monkeypatch.setenv("TTS_PROVIDER", "openai")
    session = RealtimeVoiceSession(
        conversation_id="CONV_RT",
        customer_id="CUST_0001",
        current_state=states.START,
    )
    session.add_audio_chunk(b"audio-1")
    session.add_audio_chunk(b"audio-2")
    stt_client = FakeSTTClient()
    tts_client = FakeTTSClient()

    def fake_copilot(**kwargs) -> dict:
        assert kwargs["conversation_id"] == "CONV_RT"
        assert kwargs["customer_id"] == "CUST_0001"
        assert kwargs["user_message"] == "Tôi muốn gặp nhân viên hỗ trợ."
        assert kwargs["current_state"] == states.START
        return {
            "assistant_response": "Template response.",
            "current_state": states.HUMAN_ESCALATION,
            "risk_result": {"risk_detected": True, "risk_types": ["human_request"]},
            "intent_result": {"intent": "human_request"},
            "tool_results": {},
            "guardrail_result": {"passed": True},
            "memory": {"conversation_id": "CONV_RT", "customer_id": "CUST_0001"},
        }

    result = finalize_realtime_turn(
        session=session,
        manual_stop=True,
        stt_client=stt_client,
        tts_client=tts_client,
        copilot_fn=fake_copilot,
        output_dir=tmp_path,
    )

    assert result["success"] is True
    assert result["status"] == "completed"
    assert result["transcript"] == "Tôi muốn gặp nhân viên hỗ trợ."
    assert "nhân viên hỗ trợ" in result["assistant_response"]
    assert result["current_state"] == states.HUMAN_ESCALATION
    assert result["turn_detection"]["reason"] == "manual_stop"
    assert set(result["latency"]) == set(LATENCY_FIELDS)
    assert Path(result["input_audio_path"]).read_bytes() == b"audio-1audio-2"
    assert Path(result["output_audio_path"]).read_bytes() == b"fake-audio"
    assert session.chunk_buffer.has_audio() is False
    assert session.current_state == states.HUMAN_ESCALATION
    assert session.memory == {"conversation_id": "CONV_RT", "customer_id": "CUST_0001"}
    assert len(session.conversation_history) == 2
    assert stt_client.audio_path == Path(result["input_audio_path"])
    assert tts_client.text == result["assistant_response"]


def test_finalize_realtime_turn_preserves_uploaded_audio_extension(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("STT_PROVIDER", "openai")
    monkeypatch.setenv("TTS_PROVIDER", "openai")
    session = RealtimeVoiceSession(
        conversation_id="CONV_RT_M4A",
        customer_id="CUST_0001",
        current_state=states.START,
    )
    session.add_audio_chunk(b"m4a-audio", mime_type="audio/mp4")
    stt_client = FakeSTTClient(transcript="Cho tôi biết thêm về lãi suất.")
    tts_client = FakeTTSClient()

    def fake_copilot(**kwargs) -> dict:
        return {
            "assistant_response": "Template response.",
            "current_state": states.OFFER_EXPLANATION,
            "risk_result": {"risk_detected": False, "risk_types": []},
            "intent_result": {"intent": "offer_terms_query"},
            "tool_results": {},
            "guardrail_result": {"passed": True},
            "memory": {"conversation_id": "CONV_RT_M4A", "customer_id": "CUST_0001"},
        }

    result = finalize_realtime_turn(
        session=session,
        manual_stop=True,
        stt_client=stt_client,
        tts_client=tts_client,
        copilot_fn=fake_copilot,
        output_dir=tmp_path,
    )

    assert result["success"] is True
    assert Path(result["input_audio_path"]).suffix == ".m4a"
    assert stt_client.audio_path == Path(result["input_audio_path"])


def test_finalize_realtime_turn_waits_when_turn_is_not_finalized(tmp_path) -> None:
    session = RealtimeVoiceSession(conversation_id="CONV_RT_WAIT", customer_id="CUST_0001")
    session.add_audio_chunk(b"partial")

    result = finalize_realtime_turn(session=session, output_dir=tmp_path)

    assert result["success"] is False
    assert result["status"] == "waiting"
    assert result["error_code"] == "TURN_NOT_FINALIZED"
    assert result["turn_detection"]["reason"] == "waiting_for_more_audio"
    assert session.chunk_buffer.has_audio() is True
