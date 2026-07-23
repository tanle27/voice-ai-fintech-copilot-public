"""Provider abstractions used by the v1.1 voice benchmark only."""

from src.voice_benchmark.factory import (
    build_speech_native_provider,
    build_stt_provider,
    build_tts_provider,
)

__all__ = [
    "build_speech_native_provider",
    "build_stt_provider",
    "build_tts_provider",
]
