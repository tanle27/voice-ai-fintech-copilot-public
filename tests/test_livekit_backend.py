import base64
import json
from pathlib import Path

import pytest

from src.conversation import states
from src.livekit_backend.contracts import PUBLIC_DEMO_DISCLAIMERS
from src.livekit_backend.copilot_adapter import FintechCopilotLiveKitAdapter
from src.livekit_backend.public_demo import PublicDemoAuditLogger, PublicDemoConfig, PublicDemoSafetyController
from src.livekit_backend.sessions import DemoSessionStore
from src.livekit_backend.token_service import LiveKitTokenConfigError, LiveKitTokenService


def _decode_jwt_part(token: str, index: int) -> dict:
    part = token.split(".")[index]
    padded = part + "=" * (-len(part) % 4)
    return json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))


def test_demo_session_store_uses_only_synthetic_customers_and_scenarios() -> None:
    store = DemoSessionStore()

    session = store.create_session(scenario_id="SCN_0001", participant_label="reviewer")
    response = session.to_response()

    assert response.synthetic_demo is True
    assert response.customer_id == "CUST_0001"
    assert response.scenario_id == "SCN_0001"
    assert response.room_name.startswith("demo-lks_")
    assert response.disclaimers == PUBLIC_DEMO_DISCLAIMERS
    assert store.get_session(session.session_id) is session


def test_demo_session_store_rejects_unknown_real_customer_like_id() -> None:
    store = DemoSessionStore()

    with pytest.raises(ValueError, match="Unknown synthetic customer_id"):
        store.create_session(customer_id="REAL_CUSTOMER_123")


def test_demo_session_store_expires_sessions() -> None:
    store = DemoSessionStore(session_ttl_seconds=1)
    session = store.create_session(scenario_id="SCN_0001")
    session.expires_at = "2000-01-01T00:00:00+00:00"

    with pytest.raises(ValueError, match="expired"):
        store.get_session(session.session_id)


def test_livekit_token_service_generates_room_join_jwt() -> None:
    service = LiveKitTokenService(
        api_key="api-key",
        api_secret="secret",
        url="wss://livekit.example.test",
        ttl_seconds=600,
    )

    result = service.create_access_token(
        room_name="demo-room",
        participant_identity="participant-1",
        participant_name="Reviewer",
    )
    payload = _decode_jwt_part(result["token"], 1)

    assert result["url"] == "wss://livekit.example.test"
    assert result["room_name"] == "demo-room"
    assert result["participant_identity"] == "participant-1"
    assert payload["iss"] == "api-key"
    assert payload["sub"] == "participant-1"
    assert payload["name"] == "Reviewer"
    assert payload["video"]["roomJoin"] is True
    assert payload["video"]["room"] == "demo-room"
    assert payload["video"]["canPublish"] is True
    assert payload["video"]["canSubscribe"] is True


def test_livekit_token_service_requires_server_side_config() -> None:
    service = LiveKitTokenService(api_key="", api_secret="", url="")

    with pytest.raises(LiveKitTokenConfigError):
        service.create_access_token(room_name="demo-room", participant_identity="participant-1")


def test_copilot_adapter_calls_existing_orchestrator_shape_and_updates_session() -> None:
    store = DemoSessionStore()
    session = store.create_session(customer_id="CUST_0001")
    captured = {}

    def fake_copilot(**kwargs):
        captured.update(kwargs)
        return {
            "assistant_response": "Synthetic safe response.",
            "previous_state": kwargs["current_state"],
            "current_state": states.NEEDS_DISCOVERY,
            "intent_result": {"intent": "sales_offer_inquiry"},
            "risk_result": {"risk_level": "low"},
            "guardrail_result": {"passed": True},
            "escalation_ticket": None,
            "memory": {"conversation_id": kwargs["conversation_id"], "customer_id": kwargs["customer_id"]},
        }

    adapter = FintechCopilotLiveKitAdapter(copilot_fn=fake_copilot)
    response = adapter.handle_text_turn(session=session, user_message="Tôi có khoản vay nào không?")

    assert captured["conversation_id"] == session.session_id
    assert captured["customer_id"] == "CUST_0001"
    assert captured["user_message"] == "Tôi có khoản vay nào không?"
    assert response.synthetic_demo is True
    assert response.assistant_response == "Synthetic safe response."
    assert response.guardrail_passed is True
    assert response.escalated is False
    assert session.current_state == states.NEEDS_DISCOVERY
    assert len(session.conversation_history) == 2


def test_fastapi_routes_with_mocked_services_when_fastapi_is_available() -> None:
    fastapi = pytest.importorskip("fastapi")
    testclient = pytest.importorskip("fastapi.testclient")
    assert fastapi

    from src.livekit_backend.api import create_app

    class FakeTokenService:
        def create_access_token(self, *, room_name, participant_identity, participant_name=None):
            return {
                "token": "mock-token",
                "url": "wss://livekit.example.test",
                "room_name": room_name,
                "participant_identity": participant_identity,
                "expires_in_seconds": 3600,
            }

    store = DemoSessionStore()
    app = create_app(session_store=store, token_service=FakeTokenService())
    client = testclient.TestClient(app)

    create_response = client.post(
        "/api/livekit/demo-sessions",
        json={"scenario_id": "SCN_0001", "participant_label": "Reviewer"},
    )
    assert create_response.status_code == 200
    session_payload = create_response.json()
    assert session_payload["synthetic_demo"] is True
    assert session_payload["disclaimers"] == PUBLIC_DEMO_DISCLAIMERS

    token_response = client.post(
        "/api/livekit/token",
        json={"session_id": session_payload["session_id"], "participant_identity": "reviewer-1"},
    )
    assert token_response.status_code == 200
    assert token_response.json()["token"] == "mock-token"

    root_response = client.get("/")
    assert root_response.status_code == 200
    assert root_response.json()["status"] == "ok"
    assert "/api/livekit/demo-options" in root_response.json()["routes"]

    health_response = client.get("/healthz")
    assert health_response.status_code == 200
    assert health_response.json()["status"] == "ok"


def test_fastapi_allows_configured_hosted_origin(monkeypatch) -> None:
    fastapi = pytest.importorskip("fastapi")
    testclient = pytest.importorskip("fastapi.testclient")
    assert fastapi

    from src.livekit_backend.api import create_app

    monkeypatch.setenv("ALLOWED_ORIGINS", "https://voice-demo.example.vercel.app")
    app = create_app(session_store=DemoSessionStore())
    client = testclient.TestClient(app)

    response = client.get(
        "/healthz",
        headers={"Origin": "https://voice-demo.example.vercel.app"},
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "https://voice-demo.example.vercel.app"


def test_fastapi_voice_turn_transcribes_base64_audio_with_mocked_stt(tmp_path) -> None:
    fastapi = pytest.importorskip("fastapi")
    testclient = pytest.importorskip("fastapi.testclient")
    assert fastapi

    from src.livekit_backend.api import create_app

    captured = {}

    def fake_stt(audio_path):
        captured["audio_path"] = Path(audio_path)
        return {
            "success": True,
            "provider": "mock_stt",
            "model": "mock-model",
            "language": "vi",
            "transcript": "Tôi có khoản vay nào không?",
        }

    safety = PublicDemoSafetyController(audit_logger=PublicDemoAuditLogger(tmp_path / "audit.jsonl"))
    app = create_app(
        session_store=DemoSessionStore(),
        safety_controller=safety,
        stt_fn=fake_stt,
        audio_output_dir=tmp_path / "voice",
    )
    client = testclient.TestClient(app)
    session_payload = client.post("/api/livekit/demo-sessions", json={"scenario_id": "SCN_0001"}).json()

    response = client.post(
        "/api/livekit/voice-turn",
        json={
            "session_id": session_payload["session_id"],
            "audio_base64": base64.b64encode(b"synthetic-audio").decode("ascii"),
            "mime_type": "audio/webm",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["transcript"] == "Tôi có khoản vay nào không?"
    assert payload["stt_provider"] == "mock_stt"
    assert captured["audio_path"].suffix == ".webm"
    assert captured["audio_path"].read_bytes() == b"synthetic-audio"


def test_fastapi_voice_turn_rejects_invalid_base64_audio() -> None:
    fastapi = pytest.importorskip("fastapi")
    testclient = pytest.importorskip("fastapi.testclient")
    assert fastapi

    from src.livekit_backend.api import create_app

    app = create_app(session_store=DemoSessionStore())
    client = testclient.TestClient(app)
    session_payload = client.post("/api/livekit/demo-sessions", json={"scenario_id": "SCN_0001"}).json()

    response = client.post(
        "/api/livekit/voice-turn",
        json={
            "session_id": session_payload["session_id"],
            "audio_base64": "not-base64",
            "mime_type": "audio/webm",
        },
    )

    assert response.status_code == 400
    assert "base64" in response.json()["detail"]


def test_fastapi_copilot_turn_returns_tts_audio_when_tts_succeeds(tmp_path) -> None:
    fastapi = pytest.importorskip("fastapi")
    testclient = pytest.importorskip("fastapi.testclient")
    assert fastapi

    from src.livekit_backend.api import create_app

    def fake_copilot(**kwargs):
        return {
            "assistant_response": "Xin chao, day la ban ghi am mo phong.",
            "previous_state": kwargs["current_state"],
            "current_state": kwargs["current_state"],
            "intent_result": {"intent": "sales_offer_inquiry"},
            "risk_result": {"risk_level": "low"},
            "guardrail_result": {"passed": True},
            "escalation_ticket": None,
            "memory": kwargs["memory"],
        }

    def fake_tts(text):
        assert text == "Xin chao, day la ban ghi am mo phong."
        return {
            "success": True,
            "provider": "mock_tts",
            "model": "mock-model",
            "voice": "mock-voice",
            "response_format": "mp3",
            "audio_bytes": b"assistant-audio",
        }

    app = create_app(
        session_store=DemoSessionStore(),
        copilot_adapter=FintechCopilotLiveKitAdapter(copilot_fn=fake_copilot),
        tts_fn=fake_tts,
        audio_output_dir=tmp_path / "voice",
    )
    client = testclient.TestClient(app)
    session_payload = client.post("/api/livekit/demo-sessions", json={"scenario_id": "SCN_0001"}).json()

    response = client.post(
        "/api/livekit/copilot-turn",
        json={
            "session_id": session_payload["session_id"],
            "user_message": "Toi co khoan vay nao khong?",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["assistant_audio_base64"] == base64.b64encode(b"assistant-audio").decode("ascii")
    assert payload["assistant_audio_mime_type"] == "audio/mp3"
    assert payload["tts_provider"] == "mock_tts"
    assert payload["tts_model"] == "mock-model"
    assert payload["tts_voice"] == "mock-voice"
    assert Path(payload["assistant_audio_path"]).read_bytes() == b"assistant-audio"


def test_fastapi_rejects_sensitive_identifier_text() -> None:
    fastapi = pytest.importorskip("fastapi")
    testclient = pytest.importorskip("fastapi.testclient")
    assert fastapi

    from src.livekit_backend.api import create_app

    store = DemoSessionStore()
    app = create_app(session_store=store)
    client = testclient.TestClient(app)
    session_payload = client.post("/api/livekit/demo-sessions", json={"scenario_id": "SCN_0001"}).json()

    response = client.post(
        "/api/livekit/copilot-turn",
        json={
            "session_id": session_payload["session_id"],
            "user_message": "My account number is 123456789012 and my phone is 0912345678",
        },
    )

    assert response.status_code == 400
    assert "not accepted" in response.json()["detail"]


def test_fastapi_requires_demo_password_when_enabled(tmp_path) -> None:
    fastapi = pytest.importorskip("fastapi")
    testclient = pytest.importorskip("fastapi.testclient")
    assert fastapi

    from src.livekit_backend.api import create_app

    safety = PublicDemoSafetyController(
        config=PublicDemoConfig(demo_password="demo-pass"),
        audit_logger=PublicDemoAuditLogger(tmp_path / "audit.jsonl"),
    )
    app = create_app(session_store=DemoSessionStore(), safety_controller=safety)
    client = testclient.TestClient(app)

    rejected = client.get("/api/livekit/demo-options")
    allowed = client.get("/api/livekit/demo-options", headers={"x-demo-password": "demo-pass"})

    assert rejected.status_code == 401
    assert allowed.status_code == 200


def test_fastapi_rate_limits_repeated_requests(tmp_path) -> None:
    fastapi = pytest.importorskip("fastapi")
    testclient = pytest.importorskip("fastapi.testclient")
    assert fastapi

    from src.livekit_backend.api import create_app

    safety = PublicDemoSafetyController(
        config=PublicDemoConfig(rate_limit_requests=1, rate_limit_window_seconds=60),
        audit_logger=PublicDemoAuditLogger(tmp_path / "audit.jsonl"),
    )
    app = create_app(session_store=DemoSessionStore(), safety_controller=safety)
    client = testclient.TestClient(app)

    first = client.get("/api/livekit/demo-options")
    second = client.get("/api/livekit/demo-options")

    assert first.status_code == 200
    assert second.status_code == 429


def test_fastapi_rejects_file_upload_content_type(tmp_path) -> None:
    fastapi = pytest.importorskip("fastapi")
    testclient = pytest.importorskip("fastapi.testclient")
    assert fastapi

    from src.livekit_backend.api import create_app

    safety = PublicDemoSafetyController(audit_logger=PublicDemoAuditLogger(tmp_path / "audit.jsonl"))
    app = create_app(session_store=DemoSessionStore(), safety_controller=safety)
    client = testclient.TestClient(app)

    response = client.post(
        "/api/livekit/demo-sessions",
        data="not-a-file",
        headers={"content-type": "multipart/form-data; boundary=demo"},
    )

    assert response.status_code == 415


def test_public_demo_audit_log_excludes_raw_user_text(tmp_path) -> None:
    logger = PublicDemoAuditLogger(tmp_path / "audit.jsonl")
    safety = PublicDemoSafetyController(audit_logger=logger)

    safety.audit_event(
        event_type="copilot_turn_processed",
        session=type("Session", (), {"customer_id": "CUST_0001", "scenario_id": "SCN_0001", "session_id": "LKS_1"})(),
        success=True,
        trace={
            "previous_state": "START",
            "current_state": "NEEDS_DISCOVERY",
            "tool_calls": ["get_customer_profile"],
            "selected_agent": "sales",
            "guardrail_result": {"passed": True},
            "risk_result": {"risk_level": "low", "risk_types": []},
            "escalation_ticket": None,
            "user_message": "0912345678",
        },
    )

    contents = Path(tmp_path / "audit.jsonl").read_text(encoding="utf-8")
    assert "0912345678" not in contents
    assert "get_customer_profile" in contents
