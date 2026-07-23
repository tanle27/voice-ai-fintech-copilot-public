import json
from dataclasses import dataclass

import pytest

from src.conversation import states
from src.livekit_backend.contracts import CopilotTurnResponse
from src.livekit_backend.sessions import DemoSession, DemoSessionStore
from src.livekit_backend.voice_agent_worker import (
    JsonlVoiceAgentLogger,
    LiveKitVoiceAgentWorker,
    SpeechTranscriptEvent,
)


class FakeRoomClient:
    def __init__(self, supports_barge_in: bool = True) -> None:
        self.supports_barge_in = supports_barge_in
        self.join_calls = []
        self.speak_calls = []
        self.stop_calls = []

    def join(self, *, room_name: str, participant_identity: str) -> dict:
        self.join_calls.append({"room_name": room_name, "participant_identity": participant_identity})
        return {"success": True, "room_name": room_name}

    def speak_audio(self, *, audio_bytes: bytes, mime_type: str, metadata: dict) -> dict:
        self.speak_calls.append({"audio_bytes": audio_bytes, "mime_type": mime_type, "metadata": metadata})
        return {"success": True, "published_bytes": len(audio_bytes)}

    def stop_speaking(self, *, reason: str) -> dict:
        self.stop_calls.append({"reason": reason})
        return {"success": True, "stopped": True}


class FakeTTSClient:
    def synthesize(self, text: str) -> dict:
        return {
            "success": True,
            "provider": "fake",
            "model": "fake-tts",
            "voice": "fake-voice",
            "response_format": "mp3",
            "audio_bytes": f"audio:{text}".encode("utf-8"),
        }


@dataclass
class FakeAdapter:
    response_text: str = "Dạ, tôi có thể hỗ trợ kiểm tra thông tin trong dữ liệu mô phỏng."
    escalated: bool = False

    def __post_init__(self) -> None:
        self.calls = []

    def handle_text_turn(self, *, session, user_message: str) -> CopilotTurnResponse:
        self.calls.append({"session_id": session.session_id, "user_message": user_message})
        session.current_state = states.OFFER_EXPLANATION
        trace = {
            "assistant_response": self.response_text,
            "previous_state": states.START,
            "current_state": states.OFFER_EXPLANATION,
            "intent_result": {"intent": "sales_offer_inquiry"},
            "risk_result": {"risk_level": "high" if self.escalated else "low"},
            "tool_calls": ["get_customer_profile", "check_offer_eligibility"],
            "guardrail_result": {"passed": True},
            "selected_agent": "sales",
            "escalation_ticket": {"ticket_id": "ESC_1"} if self.escalated else None,
        }
        return CopilotTurnResponse(
            session_id=session.session_id,
            customer_id=session.customer_id,
            user_message=user_message,
            assistant_response=self.response_text,
            previous_state=states.START,
            current_state=states.OFFER_EXPLANATION,
            intent="sales_offer_inquiry",
            risk_level="high" if self.escalated else "low",
            escalated=self.escalated,
            guardrail_passed=True,
            trace=trace,
        )


def _read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_voice_agent_worker_joins_room_and_logs_join(tmp_path) -> None:
    session = DemoSessionStore().create_session(scenario_id="SCN_0001")
    room = FakeRoomClient()
    logger = JsonlVoiceAgentLogger(tmp_path / "events.jsonl")
    worker = LiveKitVoiceAgentWorker(
        session=session,
        room_client=room,
        copilot_adapter=FakeAdapter(),
        tts_client=FakeTTSClient(),
        logger=logger,
    )

    result = worker.join_room()

    assert result["success"] is True
    assert room.join_calls == [{"room_name": session.room_name, "participant_identity": "fintech-copilot-agent"}]
    records = _read_jsonl(tmp_path / "events.jsonl")
    assert records[-1]["event_type"] == "voice_agent_joined"
    assert records[-1]["synthetic_demo"] is True
    assert records[-1]["selected_customer"] == session.customer_id


def test_voice_agent_worker_processes_final_transcript_speaks_and_logs_audit_fields(tmp_path) -> None:
    session = DemoSessionStore().create_session(scenario_id="SCN_0001")
    room = FakeRoomClient()
    adapter = FakeAdapter()
    worker = LiveKitVoiceAgentWorker(
        session=session,
        room_client=room,
        copilot_adapter=adapter,
        tts_client=FakeTTSClient(),
        logger=JsonlVoiceAgentLogger(tmp_path / "events.jsonl"),
    )

    result = worker.handle_transcript_event(SpeechTranscriptEvent(text="Tôi có khoản vay nào không?"))

    assert result["success"] is True
    assert result["status"] == "completed"
    assert adapter.calls[0]["user_message"] == "Tôi có khoản vay nào không?"
    assert result["assistant_response"] == adapter.response_text
    assert result["tool_calls"] == ["get_customer_profile", "check_offer_eligibility"]
    assert result["guardrail_passed"] is True
    assert result["escalated"] is False
    assert room.speak_calls[0]["mime_type"] == "audio/mp3"
    assert room.speak_calls[0]["metadata"]["synthetic_demo"] is True
    assert result["tts_result"]["provider"] == "fake"
    assert "audio_bytes" not in result["tts_result"]

    records = _read_jsonl(tmp_path / "events.jsonl")
    turn_record = records[-1]
    assert turn_record["event_type"] == "voice_agent_turn"
    assert turn_record["latency"]["total_ms"] >= 0
    assert turn_record["guardrails"] == {"passed": True}
    assert turn_record["escalation"]["escalated"] is False
    assert turn_record["tool_calls"] == ["get_customer_profile", "check_offer_eligibility"]
    assert "assistant_response" not in turn_record
    assert "transcript" not in turn_record


def test_voice_agent_worker_handles_supported_barge_in_before_final_transcript(tmp_path) -> None:
    session = DemoSessionStore().create_session(scenario_id="SCN_0002")
    room = FakeRoomClient(supports_barge_in=True)
    worker = LiveKitVoiceAgentWorker(
        session=session,
        room_client=room,
        copilot_adapter=FakeAdapter(escalated=True),
        tts_client=FakeTTSClient(),
        logger=JsonlVoiceAgentLogger(tmp_path / "events.jsonl"),
    )

    result = worker.handle_transcript_event(
        SpeechTranscriptEvent(text="Tôi mất việc rồi.", interruption_detected=True)
    )

    assert result["success"] is True
    assert result["barge_in_result"]["supported"] is True
    assert result["barge_in_result"]["status"] == "assistant_playback_stopped"
    assert room.stop_calls == [{"reason": "user_speech_detected"}]
    assert result["escalated"] is True


def test_voice_agent_worker_marks_unsupported_barge_in_without_failing_turn(tmp_path) -> None:
    session = DemoSessionStore().create_session(scenario_id="SCN_0001")
    room = FakeRoomClient(supports_barge_in=False)
    worker = LiveKitVoiceAgentWorker(
        session=session,
        room_client=room,
        copilot_adapter=FakeAdapter(),
        tts_client=FakeTTSClient(),
        logger=JsonlVoiceAgentLogger(tmp_path / "events.jsonl"),
    )

    result = worker.handle_transcript_event(SpeechTranscriptEvent(text="Lãi suất là bao nhiêu?", interruption_detected=True))

    assert result["success"] is True
    assert result["barge_in_result"]["supported"] is False
    assert result["barge_in_result"]["status"] == "barge_in_not_supported"
    assert room.stop_calls == []
    assert room.speak_calls


def test_voice_agent_worker_waits_for_final_transcript(tmp_path) -> None:
    session = DemoSessionStore().create_session(scenario_id="SCN_0001")
    room = FakeRoomClient()
    adapter = FakeAdapter()
    worker = LiveKitVoiceAgentWorker(
        session=session,
        room_client=room,
        copilot_adapter=adapter,
        tts_client=FakeTTSClient(),
        logger=JsonlVoiceAgentLogger(tmp_path / "events.jsonl"),
    )

    result = worker.handle_transcript_event(SpeechTranscriptEvent(text="Tôi có", is_final=False))

    assert result["success"] is True
    assert result["status"] == "waiting_for_final_transcript"
    assert adapter.calls == []
    assert room.speak_calls == []


def test_voice_agent_worker_rejects_non_synthetic_session(tmp_path) -> None:
    session = DemoSession(
        session_id="REAL_1",
        room_name="customer-room",
        customer_id="REAL_CUSTOMER",
        scenario_id=None,
        scenario_name=None,
        opening_user_message=None,
        current_state=states.START,
        participant_label="participant",
    )
    worker = LiveKitVoiceAgentWorker(
        session=session,
        room_client=FakeRoomClient(),
        copilot_adapter=FakeAdapter(),
        tts_client=FakeTTSClient(),
        logger=JsonlVoiceAgentLogger(tmp_path / "events.jsonl"),
    )

    with pytest.raises(ValueError, match="synthetic demo sessions"):
        worker.join_room()
