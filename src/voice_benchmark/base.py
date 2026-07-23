"""Abstract interfaces for benchmark-only voice providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path


class STTBenchmarkProvider(ABC):
    provider_name: str
    model_name: str

    @abstractmethod
    def transcribe(self, audio_path: Path | str) -> dict:
        """Transcribe one audio fixture into the provider-neutral result contract."""


class TTSBenchmarkProvider(ABC):
    provider_name: str
    model_name: str

    @abstractmethod
    def synthesize(self, text: str, output_path: Path | str | None = None) -> dict:
        """Synthesize one approved text fixture into the provider-neutral result contract."""


class SpeechNativeBenchmarkProvider(ABC):
    provider_name: str
    model_name: str

    @abstractmethod
    def process(self, audio_path: Path | str, output_path: Path | str | None = None) -> dict:
        """Process an audio fixture for architecture research only."""
