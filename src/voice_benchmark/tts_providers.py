"""TTS benchmark adapters with optional local-model support."""

from __future__ import annotations

import importlib
import importlib.util
import os
from pathlib import Path
from time import perf_counter
from typing import Any, Callable

from dotenv import load_dotenv

from src.voice.tts import synthesize_speech, tts_config
from src.voice_benchmark.base import TTSBenchmarkProvider
from src.voice_benchmark.contracts import provider_result


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SUPPORTED_OSS_DEVICES = {"cpu", "mps", "cuda"}
DEFAULT_OMNIVOICE_MODEL_ID = "k2-fsa/OmniVoice"


def oss_tts_config() -> dict:
    """Read benchmark-only local TTS settings without changing v1.0 defaults."""
    load_dotenv(PROJECT_ROOT / ".env")
    device = os.getenv("OSS_TTS_DEVICE", "cpu").strip().lower()
    return {
        "device": device if device in SUPPORTED_OSS_DEVICES else "cpu",
        "omnivoice_model": os.getenv("OMNIVOICE_MODEL", "default").strip() or "default",
    }


def oss_tts_install_status() -> dict[str, dict]:
    """Return import-only availability checks; model weights are never loaded."""
    config = oss_tts_config()
    return {
        "omnivoice": {
            "installed": _module_available("omnivoice") and _module_available("soundfile"),
            "model": config["omnivoice_model"],
            "device": config["device"],
        }
    }


class OpenAITTSBenchmarkProvider(TTSBenchmarkProvider):
    """Working benchmark adapter that delegates to the existing v1.0 TTS wrapper."""

    provider_name = "openai_tts"
    output_suffix = ".mp3"

    def __init__(self, client: Any | None = None, model: str | None = None) -> None:
        config = tts_config()
        self.client = client
        self.model_name = model or config["model"]

    def synthesize(self, text: str, output_path: Path | str | None = None) -> dict:
        started_at = perf_counter()
        try:
            result = synthesize_speech(text, client=self.client)
            if not result.get("success"):
                return provider_result(
                    success=False,
                    provider=self.provider_name,
                    model=str(result.get("model") or self.model_name),
                    output_text=str(result.get("speech_text") or text),
                    latency_ms=(perf_counter() - started_at) * 1000,
                    error=str(result.get("message") or result.get("error_code") or "TTS_FAILED"),
                )

            resolved_output_path = Path(output_path) if output_path is not None else None
            if resolved_output_path is not None:
                resolved_output_path.parent.mkdir(parents=True, exist_ok=True)
                resolved_output_path.write_bytes(result["audio_bytes"])
            return provider_result(
                success=True,
                provider=self.provider_name,
                model=str(result.get("model") or self.model_name),
                output_text=str(result.get("speech_text") or text),
                output_audio_path=resolved_output_path,
                latency_ms=(perf_counter() - started_at) * 1000,
            )
        except Exception as exc:
            return provider_result(
                success=False,
                provider=self.provider_name,
                model=self.model_name,
                output_text=text,
                latency_ms=(perf_counter() - started_at) * 1000,
                error=str(exc),
            )


class OmniVoiceTTSBenchmarkProvider(TTSBenchmarkProvider):
    """Optional OmniVoice TTS adapter for an explicitly cached local model."""

    provider_name = "omnivoice"
    output_suffix = ".wav"
    sampling_rate = 24000

    def __init__(
        self,
        model: str | None = None,
        device: str | None = None,
        allow_model_download: bool = False,
        generator: Callable[[str], Any] | None = None,
        model_loader: Callable[..., Any] | None = None,
        audio_writer: Callable[[str, Any, int], None] | None = None,
    ) -> None:
        config = oss_tts_config()
        self.model_source = model or config["omnivoice_model"]
        self.model_name = _resolve_omnivoice_model_name(self.model_source)
        self.device = _resolve_device(device or config["device"])
        self.allow_model_download = allow_model_download
        self.generator = generator
        self.model_loader = model_loader
        self.audio_writer = audio_writer
        self._model: Any | None = None

    def synthesize(self, text: str, output_path: Path | str | None = None) -> dict:
        started_at = perf_counter()
        resolved_output_path = Path(output_path) if output_path is not None else None
        try:
            if self.generator is not None:
                audio = _first_audio_sample(self.generator(text))
            else:
                if not _module_available("omnivoice") or not _module_available("soundfile"):
                    return _error_result(
                        self.provider_name,
                        self.model_name,
                        text,
                        resolved_output_path,
                        "not_installed: install OmniVoice in an isolated OSS TTS environment",
                        started_at,
                    )
                if not self.allow_model_download and not Path(self.model_source).is_dir():
                    return _error_result(
                        self.provider_name,
                        self.model_name,
                        text,
                        resolved_output_path,
                        "model_not_available: set OMNIVOICE_MODEL to an explicitly cached local model directory",
                        started_at,
                    )
                model = self._model or self._load_model()
                self._model = model
                audio = _first_audio_sample(model.generate(text=text))

            if resolved_output_path is not None:
                resolved_output_path.parent.mkdir(parents=True, exist_ok=True)
                writer = self.audio_writer or _write_wav
                writer(str(resolved_output_path), audio, self.sampling_rate)
            return provider_result(
                success=True,
                provider=self.provider_name,
                model=self.model_name,
                output_text=text,
                output_audio_path=resolved_output_path,
                latency_ms=(perf_counter() - started_at) * 1000,
            )
        except ModuleNotFoundError:
            return _error_result(
                self.provider_name,
                self.model_name,
                text,
                resolved_output_path,
                "not_installed: install OmniVoice in an isolated OSS TTS environment",
                started_at,
            )
        except ImportError:
            return _error_result(
                self.provider_name,
                self.model_name,
                text,
                resolved_output_path,
                "not_installed: install OmniVoice in an isolated OSS TTS environment",
                started_at,
            )
        except Exception as exc:
            error_prefix = "tts_failed" if self.allow_model_download else "model_not_available"
            return _error_result(
                self.provider_name,
                self.model_name,
                text,
                resolved_output_path,
                f"{error_prefix}: {exc}",
                started_at,
            )

    def _load_model(self) -> Any:
        if self.model_loader is not None:
            return self.model_loader(self.model_source, device=self.device)
        omnivoice = importlib.import_module("omnivoice")
        torch = importlib.import_module("torch")
        kwargs: dict[str, Any] = {"device_map": self.device}
        if self.device == "cuda":
            kwargs["dtype"] = torch.float16
        return omnivoice.OmniVoice.from_pretrained(self.model_source, **kwargs)


class _UnavailableTTSBenchmarkProvider(TTSBenchmarkProvider):
    """Base for benchmark candidates that remain out of scope in v1.1.2."""

    install_hint: str

    def synthesize(self, text: str, output_path: Path | str | None = None) -> dict:
        return provider_result(
            success=False,
            provider=self.provider_name,
            model=self.model_name,
            output_text=text,
            output_audio_path=output_path,
            error=f"not_installed: TODO: install and configure {self.install_hint} before benchmarking.",
        )


class FishSpeechTTSBenchmarkProvider(_UnavailableTTSBenchmarkProvider):
    provider_name = "fish_speech"
    model_name = "Fish Speech"
    install_hint = "Fish Speech and its pinned runtime dependencies"


class VietTTSTTSBenchmarkProvider(_UnavailableTTSBenchmarkProvider):
    provider_name = "viettts"
    model_name = "VietTTS / viXTTS"
    install_hint = "VietTTS or viXTTS and a pinned Vietnamese checkpoint"


def _resolve_device(value: str) -> str:
    normalized = str(value).strip().lower()
    return normalized if normalized in SUPPORTED_OSS_DEVICES else "cpu"


def _resolve_omnivoice_model_name(value: str) -> str:
    return DEFAULT_OMNIVOICE_MODEL_ID if value.strip().lower() == "default" else value


def _module_available(module_name: str) -> bool:
    return importlib.util.find_spec(module_name) is not None


def _first_audio_sample(value: Any) -> Any:
    if isinstance(value, (list, tuple)):
        if not value:
            raise ValueError("empty_audio")
        return value[0]
    return value


def _write_wav(path: str, audio: Any, sample_rate: int) -> None:
    soundfile = importlib.import_module("soundfile")
    soundfile.write(path, audio, sample_rate)


def _error_result(
    provider: str,
    model: str,
    text: str,
    output_path: Path | None,
    error: str,
    started_at: float,
) -> dict:
    return provider_result(
        success=False,
        provider=provider,
        model=model,
        output_text=text,
        output_audio_path=output_path,
        latency_ms=(perf_counter() - started_at) * 1000,
        error=error,
    )
