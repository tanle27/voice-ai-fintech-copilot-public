"""FastAPI app for the v1.5 synthetic LiveKit voice-room backend."""

from __future__ import annotations

import base64
import binascii
import os
from pathlib import Path
from time import perf_counter

try:
    from fastapi import FastAPI, HTTPException, Request
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import JSONResponse
except ImportError:
    FastAPI = None
    HTTPException = None
    Request = None
    CORSMiddleware = None
    JSONResponse = None

from dotenv import load_dotenv

from src.livekit_backend.contracts import (
    CopilotTurnRequest,
    CopilotTurnResponse,
    DemoOptionsResponse,
    DemoSessionCreateRequest,
    DemoSessionResponse,
    LiveKitTokenRequest,
    LiveKitTokenResponse,
    LiveKitVoiceTurnRequest,
    LiveKitVoiceTurnResponse,
    PUBLIC_DEMO_DISCLAIMERS,
)
from src.livekit_backend.copilot_adapter import FintechCopilotLiveKitAdapter
from src.livekit_backend.public_demo import PublicDemoSafetyController, PublicDemoSafetyError
from src.livekit_backend.sessions import DemoSessionStore
from src.livekit_backend.token_service import LiveKitTokenConfigError, LiveKitTokenService
from src.voice.audio_io import audio_bytes_to_base64, save_audio_bytes, save_tts_audio
from src.voice.stt import transcribe_audio
from src.voice.tts import synthesize_speech


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]


def _allowed_origins() -> list[str]:
    load_dotenv(PROJECT_ROOT / ".env")
    configured = str(os.getenv("ALLOWED_ORIGINS", "")).strip()
    if not configured:
        return list(DEFAULT_ALLOWED_ORIGINS)
    parsed = [origin.strip() for origin in configured.split(",") if origin.strip()]
    merged: list[str] = []
    for origin in [*DEFAULT_ALLOWED_ORIGINS, *parsed]:
        if origin not in merged:
            merged.append(origin)
    return merged


def create_app(
    *,
    session_store: DemoSessionStore | None = None,
    token_service: LiveKitTokenService | None = None,
    copilot_adapter: FintechCopilotLiveKitAdapter | None = None,
    safety_controller: PublicDemoSafetyController | None = None,
    stt_fn=None,
    tts_fn=None,
    audio_output_dir=None,
):
    if FastAPI is None or HTTPException is None or Request is None or CORSMiddleware is None or JSONResponse is None:
        exc = ImportError("fastapi is not installed")
        raise RuntimeError("FastAPI is required. Install dependencies from requirements.txt.") from exc

    store = session_store or DemoSessionStore()
    tokens = token_service or LiveKitTokenService()
    adapter = copilot_adapter or FintechCopilotLiveKitAdapter()
    safety = safety_controller or PublicDemoSafetyController()
    transcriber = stt_fn or transcribe_audio
    synthesizer = tts_fn or synthesize_speech
    voice_audio_output_dir = audio_output_dir

    app = FastAPI(
        title="Voice AI Fintech Copilot LiveKit Backend",
        version="1.5.0",
        description="Synthetic demo backend for LiveKit/WebRTC voice-room experiments.",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_allowed_origins(),
        allow_origin_regex=r"http://(localhost|127\.0\.0\.1)(:\d+)?$",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def public_demo_middleware(request: Request, call_next):
        if request.url.path.startswith("/api/livekit"):
            try:
                safety.reject_uploads(request)
                safety.require_demo_password(request)
                safety.enforce_rate_limit(request)
            except PublicDemoSafetyError as exc:
                safety.audit_event(
                    event_type="request_rejected",
                    request=request,
                    success=False,
                    detail=exc.detail,
                )
                return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
        return await call_next(request)

    @app.get("/")
    def service_root() -> dict:
        return {
            "service": "voice-ai-fintech-copilot-backend",
            "status": "ok",
            "mode": "synthetic_demo",
            "docs_url": "/docs",
            "health_url": "/healthz",
            "routes": [
                "/api/livekit/demo-options",
                "/api/livekit/demo-sessions",
                "/api/livekit/token",
                "/api/livekit/copilot-turn",
                "/api/livekit/voice-turn",
            ],
        }

    @app.get("/healthz")
    def healthcheck() -> dict:
        return {
            "status": "ok",
            "service": "voice-ai-fintech-copilot-backend",
        }

    @app.get("/api/livekit/demo-options", response_model=DemoOptionsResponse)
    def demo_options(request: Request) -> DemoOptionsResponse:
        response = store.demo_options()
        safety.audit_event(event_type="demo_options_requested", request=request, success=True)
        return response

    @app.post("/api/livekit/demo-sessions", response_model=DemoSessionResponse)
    def create_demo_session(request: DemoSessionCreateRequest, http_request: Request) -> DemoSessionResponse:
        try:
            session = store.create_session(
                customer_id=request.customer_id,
                scenario_id=request.scenario_id,
                participant_label=request.participant_label,
            )
            safety.audit_event(event_type="demo_session_created", request=http_request, session=session, success=True)
            return session.to_response()
        except ValueError as exc:
            safety.audit_event(
                event_type="demo_session_rejected",
                request=http_request,
                success=False,
                detail=str(exc),
            )
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/livekit/token", response_model=LiveKitTokenResponse)
    def create_livekit_token(request: LiveKitTokenRequest, http_request: Request) -> LiveKitTokenResponse:
        try:
            session = store.get_session(request.session_id)
            identity = request.participant_identity or f"{session.session_id}-participant"
            token_result = tokens.create_access_token(
                room_name=session.room_name,
                participant_identity=identity,
                participant_name=request.participant_name or session.participant_label,
            )
            response = LiveKitTokenResponse(
                **token_result,
                disclaimers=list(PUBLIC_DEMO_DISCLAIMERS),
            )
            safety.audit_event(event_type="demo_token_issued", request=http_request, session=session, success=True)
            return response
        except ValueError as exc:
            status_code = 410 if "expired" in str(exc).lower() else 404
            safety.audit_event(
                event_type="demo_token_rejected",
                request=http_request,
                success=False,
                detail=str(exc),
            )
            raise HTTPException(status_code=status_code, detail=str(exc)) from exc
        except LiveKitTokenConfigError as exc:
            safety.audit_event(
                event_type="demo_token_rejected",
                request=http_request,
                success=False,
                detail=str(exc),
            )
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.post("/api/livekit/copilot-turn", response_model=CopilotTurnResponse)
    def copilot_turn(request: CopilotTurnRequest, http_request: Request) -> CopilotTurnResponse:
        try:
            session = store.get_session(request.session_id)
            safety.validate_user_message(request.user_message)
            turn_started_at = perf_counter()
            response = adapter.handle_text_turn(session=session, user_message=request.user_message)
            tts_started_at = perf_counter()
            tts_result = synthesizer(response.assistant_response)
            tts_generation_ms = round((perf_counter() - tts_started_at) * 1000, 3)
            if tts_result.get("success"):
                response_format = str(tts_result.get("response_format") or "mp3")
                audio_bytes = tts_result.get("audio_bytes") or b""
                if audio_bytes:
                    output_audio_path = save_tts_audio(
                        audio_bytes,
                        conversation_id=session.session_id,
                        output_dir=voice_audio_output_dir or "data/outputs/voice",
                        extension=response_format,
                    )
                    response.assistant_audio_base64 = audio_bytes_to_base64(audio_bytes)
                    response.assistant_audio_mime_type = f"audio/{response_format}"
                    response.assistant_audio_path = str(output_audio_path)
                    response.tts_provider = str(tts_result.get("provider") or "")
                    response.tts_model = str(tts_result.get("model") or "")
                    response.tts_voice = str(tts_result.get("voice") or "")
                    response.trace["tts_result"] = {key: value for key, value in tts_result.items() if key != "audio_bytes"}
                    response.trace["tts_latency"] = {
                        "tts_generation_ms": tts_generation_ms,
                        "first_audio_response_ms": round((perf_counter() - turn_started_at) * 1000, 3),
                    }
            else:
                response.trace["tts_result"] = tts_result
                response.trace["tts_latency"] = {
                    "tts_generation_ms": tts_generation_ms,
                    "first_audio_response_ms": 0.0,
                }
            safety.audit_event(
                event_type="copilot_turn_processed",
                request=http_request,
                session=session,
                success=True,
                trace=response.trace,
            )
            return response
        except PublicDemoSafetyError as exc:
            safety.audit_event(
                event_type="copilot_turn_rejected",
                request=http_request,
                success=False,
                detail=exc.detail,
            )
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
        except ValueError as exc:
            status_code = 410 if "expired" in str(exc).lower() else 400
            safety.audit_event(
                event_type="copilot_turn_rejected",
                request=http_request,
                success=False,
                detail=str(exc),
            )
            raise HTTPException(status_code=status_code, detail=str(exc)) from exc

    @app.post("/api/livekit/voice-turn", response_model=LiveKitVoiceTurnResponse)
    def voice_turn(request: LiveKitVoiceTurnRequest, http_request: Request) -> LiveKitVoiceTurnResponse:
        try:
            session = store.get_session(request.session_id)
            audio_bytes = _decode_audio_payload(request.audio_base64)
            input_path = save_audio_bytes(
                audio_bytes,
                filename=f"{session.session_id}_voice_turn.{_audio_extension(request.mime_type)}",
                output_dir=voice_audio_output_dir or "data/outputs/voice",
            )
            stt_result = transcriber(input_path)
            if not stt_result.get("success"):
                raise ValueError(stt_result.get("message") or "Speech transcription failed.")
            transcript = str(stt_result.get("transcript") or "").strip()
            if not transcript:
                raise ValueError("Speech transcription returned an empty transcript.")
            safety.validate_user_message(transcript)
            safety.audit_event(
                event_type="voice_turn_transcribed",
                request=http_request,
                session=session,
                success=True,
                trace={
                    "stt_provider": stt_result.get("provider"),
                    "stt_model": stt_result.get("model"),
                    "language": stt_result.get("language"),
                },
            )
            return LiveKitVoiceTurnResponse(
                session_id=session.session_id,
                transcript=transcript,
                stt_provider=str(stt_result.get("provider") or "unknown"),
                stt_model=str(stt_result.get("model") or "unknown"),
                language=str(stt_result.get("language") or "vi"),
                input_audio_path=str(input_path),
                disclaimers=list(PUBLIC_DEMO_DISCLAIMERS),
            )
        except PublicDemoSafetyError as exc:
            safety.audit_event(
                event_type="voice_turn_rejected",
                request=http_request,
                success=False,
                detail=exc.detail,
            )
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
        except ValueError as exc:
            status_code = 410 if "expired" in str(exc).lower() else 400
            safety.audit_event(
                event_type="voice_turn_rejected",
                request=http_request,
                success=False,
                detail=str(exc),
            )
            raise HTTPException(status_code=status_code, detail=str(exc)) from exc

    return app


app = create_app()


def _decode_audio_payload(audio_base64: str) -> bytes:
    try:
        audio_bytes = base64.b64decode(str(audio_base64 or ""), validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("audio_base64 must be valid base64 audio.") from exc
    if not audio_bytes:
        raise ValueError("audio_base64 is required.")
    max_bytes = 8 * 1024 * 1024
    if len(audio_bytes) > max_bytes:
        raise ValueError("Audio turn is too large for the synthetic demo.")
    return audio_bytes


def _audio_extension(mime_type: str) -> str:
    normalized = str(mime_type or "").split(";")[0].strip().lower()
    return {
        "audio/webm": "webm",
        "audio/mp4": "m4a",
        "audio/mpeg": "mp3",
        "audio/wav": "wav",
        "audio/x-wav": "wav",
        "audio/ogg": "ogg",
    }.get(normalized, "webm")
