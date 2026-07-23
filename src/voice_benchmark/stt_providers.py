"""STT benchmark adapters with optional local-model support."""

from __future__ import annotations

import importlib
import importlib.util
import os
from pathlib import Path
from time import perf_counter
from typing import Any, Callable

from dotenv import load_dotenv

from src.voice.stt import OpenAISTTClient, stt_config
from src.voice_benchmark.base import STTBenchmarkProvider
from src.voice_benchmark.contracts import provider_result


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SUPPORTED_OSS_DEVICES = {"cpu", "mps", "cuda"}


def oss_stt_config() -> dict:
    """Read optional local-STT settings without changing the v1.0 defaults."""
    load_dotenv(PROJECT_ROOT / ".env")
    device = os.getenv("OSS_STT_DEVICE", "cpu").strip().lower()
    return {
        "device": device if device in SUPPORTED_OSS_DEVICES else "cpu",
        "phowhisper_model": os.getenv("PHOWHISPER_MODEL", "vinai/PhoWhisper-small"),
        "faster_whisper_model": os.getenv("FASTER_WHISPER_MODEL", "small"),
    }


def oss_stt_install_status() -> dict[str, dict]:
    """Return import-only availability checks; this never loads model weights."""
    return {
        "phowhisper": {
            "installed": _module_available("transformers") and _module_available("torch"),
            "model": oss_stt_config()["phowhisper_model"],
            "device": oss_stt_config()["device"],
        },
        "faster_whisper": {
            "installed": _module_available("faster_whisper"),
            "model": oss_stt_config()["faster_whisper_model"],
            "device": oss_stt_config()["device"],
        },
    }


class OpenAISTTBenchmarkProvider(STTBenchmarkProvider):
    """Working benchmark adapter that delegates to the existing v1.0 OpenAI client."""

    provider_name = "openai_stt"

    def __init__(self, client: Any | None = None, model: str | None = None, language: str | None = None) -> None:
        config = stt_config()
        self.client = client
        self.model_name = model or config["model"]
        self.language = language or config["language"]

    def transcribe(self, audio_path: Path | str) -> dict:
        started_at = perf_counter()
        try:
            client = self.client or OpenAISTTClient(model=self.model_name, language=self.language)
            result = client.transcribe(audio_path)
            return provider_result(
                success=bool(result.get("success")),
                provider=self.provider_name,
                model=str(result.get("model") or self.model_name),
                input_path=audio_path,
                output_text=str(result.get("transcript") or ""),
                latency_ms=(perf_counter() - started_at) * 1000,
                error=None,
            )
        except Exception as exc:
            return provider_result(
                success=False,
                provider=self.provider_name,
                model=self.model_name,
                input_path=audio_path,
                latency_ms=(perf_counter() - started_at) * 1000,
                error=str(exc),
            )


class PhoWhisperSTTBenchmarkProvider(STTBenchmarkProvider):
    """Optional PhoWhisper adapter using locally cached Hugging Face weights only."""

    provider_name = "phowhisper"

    def __init__(
        self,
        model: str | None = None,
        device: str | None = None,
        allow_model_download: bool = False,
        transcriber: Callable[[Path | str], str | dict] | None = None,
        pipeline_factory: Callable[..., Callable[..., Any]] | None = None,
    ) -> None:
        config = oss_stt_config()
        self.model_name = model or config["phowhisper_model"]
        self.device = _resolve_device(device or config["device"])
        self.allow_model_download = allow_model_download
        self.transcriber = transcriber
        self.pipeline_factory = pipeline_factory
        self._pipeline: Callable[..., Any] | None = None

    def transcribe(self, audio_path: Path | str) -> dict:
        started_at = perf_counter()
        path = Path(audio_path)
        if not path.is_file():
            return _error_result(self.provider_name, self.model_name, path, "input_audio_not_found", started_at)
        try:
            if self.transcriber is not None:
                transcript = _extract_transcript(self.transcriber(path))
            else:
                pipeline = self._pipeline or self._load_pipeline()
                self._pipeline = pipeline
                transcript = _extract_transcript(
                    pipeline(str(path), generate_kwargs={"language": "vi", "task": "transcribe"})
                )
            if not transcript:
                return _error_result(self.provider_name, self.model_name, path, "empty_transcript", started_at)
            return provider_result(
                success=True,
                provider=self.provider_name,
                model=self.model_name,
                input_path=path,
                output_text=transcript,
                latency_ms=(perf_counter() - started_at) * 1000,
            )
        except ModuleNotFoundError:
            return _error_result(self.provider_name, self.model_name, path, "not_installed: install requirements-voice-oss.txt", started_at)
        except ImportError:
            return _error_result(self.provider_name, self.model_name, path, "not_installed: install requirements-voice-oss.txt", started_at)
        except Exception as exc:
            error_prefix = "model_not_available" if not self.allow_model_download else "transcription_failed"
            return _error_result(self.provider_name, self.model_name, path, f"{error_prefix}: {exc}", started_at)

    def _load_pipeline(self) -> Callable[..., Any]:
        if self.pipeline_factory is not None:
            return self.pipeline_factory(
                model=self.model_name,
                device=self.device,
                local_files_only=not self.allow_model_download,
            )
        transformers = importlib.import_module("transformers")
        torch = importlib.import_module("torch")
        torch_dtype = torch.float16 if self.device == "cuda" else torch.float32
        model = transformers.AutoModelForSpeechSeq2Seq.from_pretrained(
            self.model_name,
            torch_dtype=torch_dtype,
            low_cpu_mem_usage=True,
            local_files_only=not self.allow_model_download,
        )
        processor = transformers.AutoProcessor.from_pretrained(
            self.model_name,
            local_files_only=not self.allow_model_download,
        )
        if self.device != "cpu":
            model.to(self.device)
        pipeline_device: int | Any = 0 if self.device == "cuda" else -1
        if self.device == "mps":
            pipeline_device = getattr(torch, "device")("mps")
        return transformers.pipeline(
            "automatic-speech-recognition",
            model=model,
            tokenizer=processor.tokenizer,
            feature_extractor=processor.feature_extractor,
            torch_dtype=torch_dtype,
            device=pipeline_device,
        )


class FasterWhisperSTTBenchmarkProvider(STTBenchmarkProvider):
    """Optional Faster-Whisper adapter using locally cached model files only."""

    provider_name = "faster_whisper"

    def __init__(
        self,
        model: str | None = None,
        device: str | None = None,
        compute_type: str | None = None,
        allow_model_download: bool = False,
        transcriber: Callable[[Path | str], str | dict] | None = None,
        model_factory: Callable[..., Any] | None = None,
    ) -> None:
        config = oss_stt_config()
        self.model_name = model or config["faster_whisper_model"]
        self.device = _resolve_device(device or config["device"])
        self.compute_type = compute_type or _default_compute_type(self.device)
        self.allow_model_download = allow_model_download
        self.transcriber = transcriber
        self.model_factory = model_factory
        self._model: Any | None = None

    def transcribe(self, audio_path: Path | str) -> dict:
        started_at = perf_counter()
        path = Path(audio_path)
        if not path.is_file():
            return _error_result(self.provider_name, self.model_name, path, "input_audio_not_found", started_at)
        if self.device == "mps" and self.transcriber is None and self.model_factory is None:
            return _error_result(
                self.provider_name,
                self.model_name,
                path,
                "unsupported_device: Faster-Whisper supports cpu or cuda in this adapter",
                started_at,
            )
        try:
            if self.transcriber is not None:
                transcript = _extract_transcript(self.transcriber(path))
            else:
                model = self._model or self._load_model()
                self._model = model
                segments, _ = model.transcribe(str(path), language="vi", task="transcribe", beam_size=5)
                transcript = " ".join(str(segment.text).strip() for segment in segments if str(segment.text).strip())
            if not transcript:
                return _error_result(self.provider_name, self.model_name, path, "empty_transcript", started_at)
            return provider_result(
                success=True,
                provider=self.provider_name,
                model=self.model_name,
                input_path=path,
                output_text=transcript,
                latency_ms=(perf_counter() - started_at) * 1000,
            )
        except ModuleNotFoundError:
            return _error_result(self.provider_name, self.model_name, path, "not_installed: install requirements-voice-oss.txt", started_at)
        except ImportError:
            return _error_result(self.provider_name, self.model_name, path, "not_installed: install requirements-voice-oss.txt", started_at)
        except Exception as exc:
            error_prefix = "model_not_available" if not self.allow_model_download else "transcription_failed"
            return _error_result(self.provider_name, self.model_name, path, f"{error_prefix}: {exc}", started_at)

    def _load_model(self) -> Any:
        if self.model_factory is not None:
            return self.model_factory(
                self.model_name,
                device=self.device,
                compute_type=self.compute_type,
                local_files_only=not self.allow_model_download,
            )
        faster_whisper = importlib.import_module("faster_whisper")
        return faster_whisper.WhisperModel(
            self.model_name,
            device=self.device,
            compute_type=self.compute_type,
            local_files_only=not self.allow_model_download,
        )


class _UnavailableSTTBenchmarkProvider(STTBenchmarkProvider):
    """Base for benchmark candidates that remain out of scope in v1.1.1."""

    install_hint: str

    def transcribe(self, audio_path: Path | str) -> dict:
        return provider_result(
            success=False,
            provider=self.provider_name,
            model=self.model_name,
            input_path=audio_path,
            error=f"not_installed: TODO: install and configure {self.install_hint} before benchmarking.",
        )


class VoxtralSTTBenchmarkProvider(_UnavailableSTTBenchmarkProvider):
    provider_name = "voxtral_realtime"
    model_name = "Voxtral Realtime"
    install_hint = "the future Voxtral Realtime benchmark adapter; streaming is out of scope for v1.1.1"


def _resolve_device(value: str) -> str:
    normalized = str(value).strip().lower()
    return normalized if normalized in SUPPORTED_OSS_DEVICES else "cpu"


def _default_compute_type(device: str) -> str:
    return "float16" if device == "cuda" else "int8"


def _module_available(module_name: str) -> bool:
    return importlib.util.find_spec(module_name) is not None


def _extract_transcript(value: str | dict | Any) -> str:
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        return str(value.get("text") or value.get("transcript") or "").strip()
    return str(getattr(value, "text", "") or "").strip()


def _error_result(provider: str, model: str, input_path: Path, error: str, started_at: float) -> dict:
    return provider_result(
        success=False,
        provider=provider,
        model=model,
        input_path=input_path,
        latency_ms=(perf_counter() - started_at) * 1000,
        error=error,
    )
