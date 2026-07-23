"""OpenAI speech-to-text wrapper for Vietnamese voice input."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_STT_PROVIDER = "openai"
DEFAULT_STT_MODEL = "gpt-4o-mini-transcribe"
DEFAULT_LANGUAGE = "vi"


class STTClientError(RuntimeError):
    """Raised when speech-to-text cannot produce a transcript."""


def stt_config() -> dict:
    load_dotenv(PROJECT_ROOT / ".env")
    return {
        "provider": os.getenv("STT_PROVIDER", DEFAULT_STT_PROVIDER),
        "model": os.getenv("STT_MODEL", DEFAULT_STT_MODEL),
        "language": os.getenv("VOICE_LANGUAGE", DEFAULT_LANGUAGE),
    }


class OpenAISTTClient:
    def __init__(self, model: str | None = None, language: str | None = None, timeout: float = 30.0) -> None:
        load_dotenv(PROJECT_ROOT / ".env")
        config = stt_config()
        self.model = model or config["model"]
        self.language = language or config["language"]
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise STTClientError("The openai package is not installed.") from exc
        try:
            self._client = OpenAI(timeout=timeout)
        except Exception as exc:
            raise STTClientError(f"Unable to initialize OpenAI STT client: {exc}") from exc

    def transcribe(self, audio_path: Path | str) -> dict:
        path = Path(audio_path)
        if not path.exists():
            raise STTClientError(f"Audio file not found: {path}")
        try:
            with path.open("rb") as audio_file:
                transcript = self._client.audio.transcriptions.create(
                    model=self.model,
                    file=audio_file,
                    language=self.language,
                )
        except Exception as exc:
            raise STTClientError(f"OpenAI transcription failed: {exc}") from exc
        text = _extract_text(transcript)
        if not text:
            raise STTClientError("OpenAI transcription returned empty text.")
        return {
            "success": True,
            "provider": "openai",
            "model": self.model,
            "language": self.language,
            "transcript": text,
        }


def transcribe_audio(audio_path: Path | str, client: Any | None = None) -> dict:
    config = stt_config()
    if config["provider"] != "openai":
        return {
            "success": False,
            "error_code": "UNSUPPORTED_STT_PROVIDER",
            "message": f"Unsupported STT_PROVIDER: {config['provider']}",
        }
    try:
        stt_client = client or OpenAISTTClient(model=config["model"], language=config["language"])
        return stt_client.transcribe(audio_path)
    except Exception as exc:
        return {
            "success": False,
            "error_code": "STT_FAILED",
            "message": str(exc),
            "provider": config["provider"],
            "model": config["model"],
            "language": config["language"],
        }


def _extract_text(transcript: Any) -> str:
    if isinstance(transcript, str):
        return transcript.strip()
    text = getattr(transcript, "text", "")
    if text:
        return str(text).strip()
    if isinstance(transcript, dict):
        return str(transcript.get("text", "")).strip()
    return ""
