"""Audio file helpers for uploaded voice demo artifacts."""

from __future__ import annotations

import base64
from pathlib import Path
from uuid import uuid4


DEFAULT_VOICE_OUTPUT_DIR = Path("data/outputs/voice")


def save_audio_bytes(
    audio_bytes: bytes,
    *,
    filename: str | None = None,
    output_dir: Path | str = DEFAULT_VOICE_OUTPUT_DIR,
) -> Path:
    if not audio_bytes:
        raise ValueError("audio_bytes is required.")
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    safe_name = _safe_filename(filename or f"voice_input_{uuid4().hex}.wav")
    path = output_path / safe_name
    path.write_bytes(audio_bytes)
    return path


def save_tts_audio(
    audio_bytes: bytes,
    *,
    conversation_id: str,
    output_dir: Path | str = DEFAULT_VOICE_OUTPUT_DIR,
    extension: str = "mp3",
) -> Path:
    if not audio_bytes:
        raise ValueError("audio_bytes is required.")
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    path = output_path / f"{_safe_filename(conversation_id)}_assistant.{extension.lstrip('.')}"
    path.write_bytes(audio_bytes)
    return path


def audio_bytes_to_base64(audio_bytes: bytes) -> str:
    return base64.b64encode(audio_bytes).decode("ascii")


def _safe_filename(filename: str) -> str:
    keep = []
    for char in str(filename):
        keep.append(char if char.isalnum() or char in {"-", "_", "."} else "_")
    safe_name = "".join(keep).strip("._")
    return safe_name or f"audio_{uuid4().hex}.wav"
