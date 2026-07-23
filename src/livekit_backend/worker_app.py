"""Local development runner for the synthetic LiveKit voice-agent worker."""

from __future__ import annotations

import argparse
import os
import time
from pathlib import Path

from dotenv import load_dotenv

from src.livekit_backend.sessions import DemoSessionStore
from src.livekit_backend.voice_agent_worker import (
    DEFAULT_AGENT_IDENTITY,
    LiveKitVoiceAgentWorker,
    SpeechTranscriptEvent,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class LocalDryRunRoomClient:
    """Local room client used until a real LiveKit worker transport is added."""

    supports_barge_in = True

    def join(self, *, room_name: str, participant_identity: str) -> dict:
        return {
            "success": True,
            "mode": "local_dry_run",
            "room_name": room_name,
            "participant_identity": participant_identity,
        }

    def speak_audio(self, *, audio_bytes: bytes, mime_type: str, metadata: dict) -> dict:
        return {
            "success": True,
            "mode": "local_dry_run",
            "mime_type": mime_type,
            "published_bytes": len(audio_bytes),
            "metadata": metadata,
        }

    def stop_speaking(self, *, reason: str) -> dict:
        return {
            "success": True,
            "mode": "local_dry_run",
            "reason": reason,
        }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the synthetic LiveKit voice-agent worker.")
    parser.add_argument(
        "--scenario-id",
        default=os.getenv("WORKER_SCENARIO_ID", "SCN_0001"),
        help="Synthetic scenario to bind to the worker session.",
    )
    parser.add_argument(
        "--customer-id",
        default=os.getenv("WORKER_CUSTOMER_ID"),
        help="Synthetic customer ID when no scenario is provided.",
    )
    parser.add_argument(
        "--participant-label",
        default=os.getenv("WORKER_PARTICIPANT_LABEL", "voice_worker"),
        help="Synthetic participant label for the demo session.",
    )
    parser.add_argument(
        "--worker-mode",
        default=os.getenv("WORKER_MODE", "local_dry_run"),
        choices=["local_dry_run", "idle"],
        help="Worker bootstrap mode.",
    )
    parser.add_argument(
        "--idle-seconds",
        type=float,
        default=float(os.getenv("WORKER_IDLE_SECONDS", "2.0")),
        help="Heartbeat interval for idle mode.",
    )
    parser.add_argument(
        "--transcript",
        default=os.getenv("WORKER_DEMO_TRANSCRIPT", ""),
        help="Optional transcript to process once during startup.",
    )
    return parser.parse_args()


def main() -> int:
    load_dotenv(PROJECT_ROOT / ".env")
    args = parse_args()
    _validate_runtime_env(args)

    store = DemoSessionStore()
    session = store.create_session(
        customer_id=args.customer_id,
        scenario_id=args.scenario_id,
        participant_label=args.participant_label,
    )
    room_client = LocalDryRunRoomClient()
    worker = LiveKitVoiceAgentWorker(
        session=session,
        room_client=room_client,
        participant_identity=os.getenv("WORKER_PARTICIPANT_IDENTITY", DEFAULT_AGENT_IDENTITY),
    )
    join_result = worker.join_room()
    _print_status("joined", join_result)

    transcript = str(args.transcript or "").strip()
    if transcript:
        result = worker.handle_transcript_event(SpeechTranscriptEvent(text=transcript, is_final=True, language="vi"))
        _print_status("processed_turn", result)

    if args.worker_mode == "idle":
        _print_idle_banner(session.session_id, session.room_name, args.idle_seconds)
        try:
            while True:
                time.sleep(args.idle_seconds)
                print(
                    f"[worker] heartbeat session={session.session_id} room={session.room_name} mode={args.worker_mode}",
                    flush=True,
                )
        except KeyboardInterrupt:
            print("[worker] stopped", flush=True)
            return 0

    print("[worker] local dry-run complete", flush=True)
    return 0


def _validate_required_env(required_names: list[str]) -> None:
    missing = [name for name in required_names if not os.getenv(name)]
    if missing:
        missing_list = ", ".join(missing)
        raise SystemExit(f"Missing required environment variables: {missing_list}")


def _validate_runtime_env(args: argparse.Namespace) -> None:
    required_names: list[str] = []
    transcript = str(args.transcript or "").strip()
    if transcript:
        required_names.append("OPENAI_API_KEY")
    if required_names:
        _validate_required_env(required_names)


def _print_status(label: str, payload: dict) -> None:
    print(f"[worker] {label}: {payload}", flush=True)


def _print_idle_banner(session_id: str, room_name: str, idle_seconds: float) -> None:
    print(
        (
            "[worker] running in idle mode for local development. "
            f"session={session_id} room={room_name} heartbeat={idle_seconds}s"
        ),
        flush=True,
    )


if __name__ == "__main__":
    raise SystemExit(main())
