"""OpenAI text-to-speech wrapper for Vietnamese assistant output."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from src.voice.formatting import normalize_vietnamese_tts_text


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TTS_PROVIDER = "openai"
DEFAULT_TTS_MODEL = "gpt-4o-mini-tts"
DEFAULT_TTS_VOICE = "alloy"
DEFAULT_RESPONSE_FORMAT = "mp3"


class TTSClientError(RuntimeError):
    """Raised when text-to-speech cannot produce audio."""


def tts_config() -> dict:
    load_dotenv(PROJECT_ROOT / ".env")
    return {
        "provider": os.getenv("TTS_PROVIDER", DEFAULT_TTS_PROVIDER),
        "model": os.getenv("TTS_MODEL", DEFAULT_TTS_MODEL),
        "voice": os.getenv("TTS_VOICE", DEFAULT_TTS_VOICE),
        "response_format": os.getenv("TTS_RESPONSE_FORMAT", DEFAULT_RESPONSE_FORMAT),
    }


class OpenAITTSClient:
    def __init__(
        self,
        model: str | None = None,
        voice: str | None = None,
        response_format: str | None = None,
        timeout: float = 30.0,
    ) -> None:
        load_dotenv(PROJECT_ROOT / ".env")
        config = tts_config()
        self.model = model or config["model"]
        self.voice = voice or config["voice"]
        self.response_format = response_format or config["response_format"]
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise TTSClientError("The openai package is not installed.") from exc
        try:
            self._client = OpenAI(timeout=timeout)
        except Exception as exc:
            raise TTSClientError(f"Unable to initialize OpenAI TTS client: {exc}") from exc

    def synthesize(self, text: str) -> dict:
        if not text.strip():
            raise TTSClientError("text is required.")
        try:
            response = self._client.audio.speech.create(
                model=self.model,
                voice=self.voice,
                input=text,
                response_format=self.response_format,
            )
        except Exception as exc:
            raise TTSClientError(f"OpenAI speech generation failed: {exc}") from exc
        audio_bytes = _response_to_bytes(response)
        if not audio_bytes:
            raise TTSClientError("OpenAI speech generation returned empty audio.")
        return {
            "success": True,
            "provider": "openai",
            "model": self.model,
            "voice": self.voice,
            "response_format": self.response_format,
            "audio_bytes": audio_bytes,
        }


def synthesize_speech(text: str, client: Any | None = None) -> dict:
    config = tts_config()
    if config["provider"] != "openai":
        return {
            "success": False,
            "error_code": "UNSUPPORTED_TTS_PROVIDER",
            "message": f"Unsupported TTS_PROVIDER: {config['provider']}",
        }
    try:
        speech_text = normalize_vietnamese_tts_text(text)
        tts_client = client or OpenAITTSClient(
            model=config["model"],
            voice=config["voice"],
            response_format=config["response_format"],
        )
        result = tts_client.synthesize(speech_text)
        result.setdefault("speech_text", speech_text)
        return result
    except Exception as exc:
        return {
            "success": False,
            "error_code": "TTS_FAILED",
            "message": str(exc),
            "provider": config["provider"],
            "model": config["model"],
            "voice": config["voice"],
        }


def _response_to_bytes(response: Any) -> bytes:
    if isinstance(response, bytes):
        return response
    content = getattr(response, "content", None)
    if isinstance(content, bytes):
        return content
    if hasattr(response, "read"):
        data = response.read()
        if isinstance(data, bytes):
            return data
    if hasattr(response, "iter_bytes"):
        return b"".join(response.iter_bytes())
    return b""

