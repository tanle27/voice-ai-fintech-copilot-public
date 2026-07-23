from src.conversation import states
from src.streaming import StreamingConversationPipeline, StreamingConversationSession, TurnDetector
from src.streaming.stream_metrics import STREAMING_LATENCY_RESULT_FIELDS
from src.streaming.partial_transcript import PartialTranscriptState


def test_partial_transcript_state_tracks_partial_and_final_text() -> None:
    transcript = PartialTranscriptState()

    partial = transcript.update_partial("Toi muon", latency_ms=10.5)
    final = transcript.confirm_final("Toi muon gap nhan vien.", latency_ms=30.0)

    assert partial.is_final is False
    assert final.is_final is True
    assert transcript.current_text() == "Toi muon gap nhan vien."
    assert transcript.snapshot()["event_count"] == 2


def test_receive_audio_chunk_updates_partial_without_calling_copilot() -> None:
    calls = []

    def fake_copilot(**kwargs):
        calls.append(kwargs)
        return {"assistant_response": "Should not happen."}

    pipeline = StreamingConversationPipeline(copilot_fn=fake_copilot)
    session = StreamingConversationSession(conversation_id="CONV_SCV_1", customer_id="CUST_0001")

    result = pipeline.receive_audio_chunk(
        session,
        b"audio",
        partial_text="Cho toi biet them",
        confidence=0.8,
    )

    assert result["success"] is True
    assert result["status"] == "partial_transcript"
    assert result["partial_transcript"] == "Cho toi biet them"
    assert result["copilot_called"] is False
    assert calls == []
    assert session.chunk_count() == 1
    assert session.conversation_history == []
    assert session.metrics.snapshot()["time_to_first_partial_ms"] >= 0


def test_finalize_turn_waits_until_manual_stop_or_silence() -> None:
    pipeline = StreamingConversationPipeline()
    session = StreamingConversationSession(conversation_id="CONV_SCV_WAIT", customer_id="CUST_0001")

    pipeline.receive_audio_chunk(session, b"audio", partial_text="Toi bi tre han")
    result = pipeline.finalize_turn(session)

    assert result["success"] is False
    assert result["status"] == "waiting"
    assert result["error_code"] == "STREAM_TURN_NOT_FINALIZED"
    assert result["copilot_called"] is False
    assert session.conversation_history == []


def test_finalize_turn_calls_copilot_once_after_final_transcript() -> None:
    calls = []

    def fake_copilot(**kwargs):
        calls.append(kwargs)
        return {
            "assistant_response": "Synthetic safe answer.",
            "previous_state": kwargs["current_state"],
            "current_state": states.OFFER_EXPLANATION,
            "memory": {
                "conversation_id": kwargs["conversation_id"],
                "customer_id": kwargs["customer_id"],
                "last_intent": "offer_terms_query",
            },
        }

    pipeline = StreamingConversationPipeline(copilot_fn=fake_copilot)
    session = StreamingConversationSession(
        conversation_id="CONV_SCV_FINAL",
        customer_id="CUST_0001",
        current_state=states.START,
    )

    pipeline.receive_audio_chunk(session, b"audio-1", partial_text="Cho toi")
    pipeline.receive_audio_chunk(session, b"audio-2", partial_text="Cho toi biet them ve lai suat")
    pipeline.request_manual_stop(session)
    result = pipeline.finalize_turn(session)

    assert result["success"] is True
    assert result["status"] == "completed"
    assert result["copilot_called"] is True
    assert result["transcript"] == "Cho toi biet them ve lai suat"
    assert result["assistant_response"] == "Synthetic safe answer."
    assert result["current_state"] == states.OFFER_EXPLANATION
    assert len(calls) == 1
    assert calls[0]["user_message"] == "Cho toi biet them ve lai suat"
    assert calls[0]["conversation_history"] == []
    assert session.current_state == states.OFFER_EXPLANATION
    assert session.memory["last_intent"] == "offer_terms_query"
    assert len(session.conversation_history) == 2
    assert result["final_transcript_event"]["is_final"] is True
    assert result["latency"]["time_to_first_partial_ms"] >= 0
    assert result["latency"]["time_to_final_transcript_ms"] >= result["latency"]["time_to_first_partial_ms"]
    assert result["latency"]["agent_ms"] >= 0


def test_finalize_turn_preserves_memory_and_history_across_turns() -> None:
    seen_histories = []

    def fake_copilot(**kwargs):
        seen_histories.append(list(kwargs["conversation_history"]))
        return {
            "assistant_response": f"Reply to {kwargs['user_message']}",
            "previous_state": kwargs["current_state"],
            "current_state": states.COLLECTION_REMINDER,
            "memory": {
                **(kwargs["memory"] or {}),
                "conversation_id": kwargs["conversation_id"],
                "customer_id": kwargs["customer_id"],
                "turn_count": len(seen_histories),
            },
        }

    pipeline = StreamingConversationPipeline(copilot_fn=fake_copilot)
    session = StreamingConversationSession(conversation_id="CONV_SCV_MEMORY", customer_id="CUST_0002")

    pipeline.receive_audio_chunk(session, b"audio-1", partial_text="Toi bi tre han bao nhieu ngay")
    pipeline.request_manual_stop(session)
    first = pipeline.finalize_turn(session)

    session.manual_stop_requested = False
    session.audio_chunks.clear()
    session.start_listening()
    pipeline.receive_audio_chunk(session, b"audio-2", partial_text="Toi co the tra ngay mai khong")
    pipeline.request_manual_stop(session)
    second = pipeline.finalize_turn(session)

    assert first["success"] is True
    assert second["success"] is True
    assert len(seen_histories[0]) == 0
    assert len(seen_histories[1]) == 2
    assert session.memory["turn_count"] == 2
    assert len(session.conversation_history) == 4


def test_turn_detector_can_finalize_on_silence_threshold() -> None:
    detector = TurnDetector(silence_threshold_ms=500, enable_silence_detection=True)

    waiting = detector.evaluate(chunk_count=1, has_partial_transcript=True, silence_ms=200)
    final = detector.evaluate(chunk_count=1, has_partial_transcript=True, silence_ms=650)

    assert waiting.should_finalize is False
    assert waiting.reason == "waiting_for_turn_end"
    assert final.should_finalize is True
    assert final.reason == "silence_threshold"


def test_finalize_turn_writes_structured_latency_result(tmp_path) -> None:
    def fake_copilot(**kwargs):
        return {
            "assistant_response": "Synthetic safe answer.",
            "previous_state": kwargs["current_state"],
            "current_state": states.OFFER_EXPLANATION,
            "latency": {
                "intent_classification_ms": 1.2,
                "risk_detection_ms": 2.3,
                "tool_call_ms": 3.4,
                "rag_retrieval_ms": 4.5,
                "agent_response_ms": 5.6,
            },
            "memory": {
                "conversation_id": kwargs["conversation_id"],
                "customer_id": kwargs["customer_id"],
            },
        }

    latency_path = tmp_path / "streaming_conversation_latency.csv"
    pipeline = StreamingConversationPipeline(copilot_fn=fake_copilot, latency_log_path=latency_path)
    session = StreamingConversationSession(conversation_id="CONV_LATENCY", customer_id="CUST_0001")

    pipeline.receive_audio_chunk(session, b"audio", duration_ms=400, partial_text="Toi muon hoi lai suat")
    pipeline.request_manual_stop(session)
    result = pipeline.finalize_turn(session)

    assert result["success"] is True
    assert set(STREAMING_LATENCY_RESULT_FIELDS).issubset(result["latency_result"])
    assert result["latency_result"]["conversation_id"] == "CONV_LATENCY"
    assert result["latency_result"]["turn_id"].startswith("TURN_")
    assert result["latency_result"]["audio_capture_ms"] >= 0
    assert result["latency_result"]["first_audio_chunk_ms"] >= 0
    assert result["latency_result"]["first_partial_transcript_ms"] >= 0
    assert result["latency_result"]["final_transcript_ms"] >= result["latency_result"]["first_partial_transcript_ms"]
    assert result["latency_result"]["intent_classification_ms"] == 1.2
    assert result["latency_result"]["risk_detection_ms"] == 2.3
    assert result["latency_result"]["tool_call_ms"] == 3.4
    assert result["latency_result"]["rag_retrieval_ms"] == 4.5
    assert result["latency_result"]["agent_response_ms"] == 5.6
    assert result["latency_result"]["bottleneck_stage"] != ""
    assert latency_path.exists()
    assert "CONV_LATENCY" in latency_path.read_text(encoding="utf-8")


def test_finalize_turn_reuses_same_turn_result_and_cached_tts(tmp_path) -> None:
    copilot_calls = []
    tts_calls = []

    def fake_copilot(**kwargs):
        copilot_calls.append(kwargs)
        return {
            "assistant_response": "Cached response.",
            "previous_state": kwargs["current_state"],
            "current_state": states.OFFER_EXPLANATION,
            "memory": {
                "conversation_id": kwargs["conversation_id"],
                "customer_id": kwargs["customer_id"],
            },
        }

    def fake_tts(text: str):
        tts_calls.append(text)
        return {
            "success": True,
            "provider": "fake",
            "model": "fake-tts",
            "voice": "fake",
            "audio_bytes": b"audio",
        }

    pipeline = StreamingConversationPipeline(
        copilot_fn=fake_copilot,
        tts_fn=fake_tts,
        latency_log_path=tmp_path / "latency.csv",
    )
    session = StreamingConversationSession(conversation_id="CONV_CACHE", customer_id="CUST_0001")

    pipeline.receive_audio_chunk(session, b"audio", partial_text="Cho toi biet them ve lai suat")
    pipeline.request_manual_stop(session)
    first = pipeline.finalize_turn(session)
    second = pipeline.finalize_turn(session, final_text="Cho toi biet them ve lai suat", manual_stop=True)

    assert first["success"] is True
    assert second["success"] is True
    assert len(copilot_calls) == 1
    assert tts_calls == ["Cached response."]
    assert first["latency_result"]["turn_id"] == second["latency_result"]["turn_id"]
