# Backend

The FastAPI public-demo backend lives in `src/livekit_backend/`.

Useful entry points:

- API app: `src.livekit_backend.api:app`
- Session and synthetic scenario handling: `src/livekit_backend/sessions.py`
- Public demo safety checks: `src/livekit_backend/public_demo.py`
- LiveKit token service: `src/livekit_backend/token_service.py`
- Copilot adapter: `src/livekit_backend/copilot_adapter.py`
- Worker bootstrap: `src/livekit_backend/worker_app.py`

The Streamlit app is staged under `backend/streamlit_app/` for convenience, but the original import paths remain unchanged.
