"""Assistant playback state control for the v1.4 barge-in prototype."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


PLAYBACK_IDLE = "idle"
PLAYBACK_SPEAKING = "speaking"
PLAYBACK_INTERRUPTED = "interrupted"
PLAYBACK_STOPPED = "stopped"
PLAYBACK_STATES = {
    PLAYBACK_IDLE,
    PLAYBACK_SPEAKING,
    PLAYBACK_INTERRUPTED,
    PLAYBACK_STOPPED,
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass
class PlaybackController:
    state: str = PLAYBACK_IDLE
    response_text: str = ""
    audio_path: str | None = None
    interrupted: bool = False
    interruption_reason: str = ""
    started_at: str | None = None
    stopped_at: str | None = None

    def start(self, *, response_text: str, audio_path: str | None = None) -> dict:
        self.state = PLAYBACK_SPEAKING
        self.response_text = str(response_text or "")
        self.audio_path = audio_path
        self.interrupted = False
        self.interruption_reason = ""
        self.started_at = _utc_now()
        self.stopped_at = None
        return self.snapshot()

    def stop(self, *, reason: str = "stopped") -> dict:
        self.state = PLAYBACK_INTERRUPTED if reason == "interrupted" else PLAYBACK_STOPPED
        self.interrupted = reason == "interrupted"
        self.interruption_reason = reason
        self.stopped_at = _utc_now()
        return self.snapshot()

    def reset(self) -> None:
        self.state = PLAYBACK_IDLE
        self.response_text = ""
        self.audio_path = None
        self.interrupted = False
        self.interruption_reason = ""
        self.started_at = None
        self.stopped_at = None

    def can_interrupt(self) -> bool:
        return self.state == PLAYBACK_SPEAKING

    def snapshot(self) -> dict:
        return {
            "state": self.state,
            "response_text": self.response_text,
            "audio_path": self.audio_path,
            "interrupted": self.interrupted,
            "interruption_reason": self.interruption_reason,
            "started_at": self.started_at,
            "stopped_at": self.stopped_at,
        }
