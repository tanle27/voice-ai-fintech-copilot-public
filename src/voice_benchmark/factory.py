"""Factories for selecting benchmark adapters without changing the v1.0 voice path."""

from __future__ import annotations

from src.voice_benchmark.speech_native_providers import (
    InteractiveOmniSpeechNativeBenchmarkProvider,
    MiniMindOSpeechNativeBenchmarkProvider,
    MiniOmniSpeechNativeBenchmarkProvider,
)
from src.voice_benchmark.stt_providers import (
    FasterWhisperSTTBenchmarkProvider,
    OpenAISTTBenchmarkProvider,
    PhoWhisperSTTBenchmarkProvider,
    VoxtralSTTBenchmarkProvider,
)
from src.voice_benchmark.tts_providers import (
    FishSpeechTTSBenchmarkProvider,
    OmniVoiceTTSBenchmarkProvider,
    OpenAITTSBenchmarkProvider,
    VietTTSTTSBenchmarkProvider,
)


STT_PROVIDERS = {
    "openai": OpenAISTTBenchmarkProvider,
    "phowhisper": PhoWhisperSTTBenchmarkProvider,
    "faster_whisper": FasterWhisperSTTBenchmarkProvider,
    "voxtral": VoxtralSTTBenchmarkProvider,
}
TTS_PROVIDERS = {
    "openai": OpenAITTSBenchmarkProvider,
    "omnivoice": OmniVoiceTTSBenchmarkProvider,
    "fish_speech": FishSpeechTTSBenchmarkProvider,
    "viettts": VietTTSTTSBenchmarkProvider,
}
SPEECH_NATIVE_PROVIDERS = {
    "mini_omni": MiniOmniSpeechNativeBenchmarkProvider,
    "interactive_omni": InteractiveOmniSpeechNativeBenchmarkProvider,
    "minimind_o": MiniMindOSpeechNativeBenchmarkProvider,
}


def build_stt_provider(provider: str, **kwargs):
    return _build(STT_PROVIDERS, provider, **kwargs)


def build_tts_provider(provider: str, **kwargs):
    return _build(TTS_PROVIDERS, provider, **kwargs)


def build_speech_native_provider(provider: str, **kwargs):
    return _build(SPEECH_NATIVE_PROVIDERS, provider, **kwargs)


def _build(registry: dict[str, type], provider: str, **kwargs):
    normalized = provider.strip().lower().replace("-", "_")
    try:
        return registry[normalized](**kwargs)
    except KeyError as exc:
        supported = ", ".join(sorted(registry))
        raise ValueError(f"Unsupported benchmark provider '{provider}'. Supported providers: {supported}.") from exc
