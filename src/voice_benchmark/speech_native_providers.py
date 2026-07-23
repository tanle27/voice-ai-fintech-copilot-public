"""Speech-native benchmark adapters kept separate from modular STT/TTS providers."""

from __future__ import annotations

import importlib
import importlib.util
import os
import sys
import tempfile
from pathlib import Path
from time import perf_counter
from typing import Any, Callable

from dotenv import load_dotenv

from src.voice_benchmark.base import SpeechNativeBenchmarkProvider
from src.voice_benchmark.contracts import provider_result


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SUPPORTED_OSS_DEVICES = {"cpu", "mps", "cuda"}


def speech_native_config() -> dict:
    """Read benchmark-only speech-native settings without changing the voice product path."""
    load_dotenv(PROJECT_ROOT / ".env")
    device = os.getenv("OSS_SPEECH_NATIVE_DEVICE", "cpu").strip().lower()
    return {
        "device": device if device in SUPPORTED_OSS_DEVICES else "cpu",
        "mini_omni_model": os.getenv("MINI_OMNI_MODEL", "default").strip() or "default",
        "mini_omni_pythonpath": os.getenv("MINI_OMNI_PYTHONPATH", "").strip(),
    }


def speech_native_install_status() -> dict[str, dict]:
    """Return import-only availability checks for optional speech-native candidates."""
    config = speech_native_config()
    return {
        "mini_omni": {
            "installed": _module_available("mini_omni"),
            "model": config["mini_omni_model"],
            "device": config["device"],
        },
        "interactive_omni": {
            "installed": False,
            "model": "placeholder",
            "device": config["device"],
        },
        "minimind_o": {
            "installed": False,
            "model": "placeholder",
            "device": config["device"],
        },
    }


class _UnavailableSpeechNativeBenchmarkProvider(SpeechNativeBenchmarkProvider):
    """Research-only placeholder; never bypasses the governed v1.0 text control path."""

    install_hint: str

    def process(self, audio_path: Path | str, output_path: Path | str | None = None) -> dict:
        return provider_result(
            success=False,
            provider=self.provider_name,
            model=self.model_name,
            input_path=audio_path,
            output_audio_path=output_path,
            error=(
                "MODEL_NOT_INSTALLED: TODO: install and configure "
                f"{self.install_hint} for research benchmarking. "
                "Do not use direct output to bypass state, tools, guardrails, or escalation."
            ),
        )


class MiniOmniSpeechNativeBenchmarkProvider(SpeechNativeBenchmarkProvider):
    """Optional Mini-Omni benchmark adapter for offline synthetic replay only."""

    provider_name = "mini_omni"
    model_name = "Mini-Omni"

    def __init__(
        self,
        model: str | None = None,
        device: str | None = None,
        allow_model_download: bool = False,
        processor: Callable[[Path | str], str | dict] | None = None,
        model_loader: Callable[..., Any] | None = None,
    ) -> None:
        config = speech_native_config()
        self.model_source = model or config["mini_omni_model"]
        self.device = _resolve_device(device or config["device"])
        self.allow_model_download = allow_model_download
        self.processor = processor
        self.model_loader = model_loader
        self._model: Any | None = None

    def process(self, audio_path: Path | str, output_path: Path | str | None = None) -> dict:
        started_at = perf_counter()
        path = Path(audio_path)
        try:
            if self.processor is not None:
                if not path.is_file():
                    return _error_result(
                        self.provider_name,
                        self.model_name,
                        path,
                        output_path,
                        "input_audio_not_found",
                        started_at,
                    )
                output_text = _extract_text(self.processor(path))
            else:
                if not _module_available("mini_omni"):
                    return _error_result(
                        self.provider_name,
                        self.model_name,
                        path,
                        output_path,
                        "not_installed: install Mini-Omni in an isolated speech-native benchmark environment",
                        started_at,
                    )
                if not path.is_file():
                    return _error_result(
                        self.provider_name,
                        self.model_name,
                        path,
                        output_path,
                        "input_audio_not_found",
                        started_at,
                    )
                if not self.allow_model_download and self.model_source != "default" and not Path(self.model_source).exists():
                    return _error_result(
                        self.provider_name,
                        self.model_name,
                        path,
                        output_path,
                        "model_not_available: set MINI_OMNI_MODEL to an explicitly cached local model path",
                        started_at,
                    )
                model = self._model or self._load_model()
                self._model = model
                output_text = _extract_text(_invoke_model(model, path))
            if not output_text:
                return _error_result(
                    self.provider_name,
                    self.model_name,
                    path,
                    output_path,
                    "empty_output_text",
                    started_at,
                )
            return provider_result(
                success=True,
                provider=self.provider_name,
                model=self.model_name,
                input_path=path,
                output_text=output_text,
                output_audio_path=output_path,
                latency_ms=(perf_counter() - started_at) * 1000,
            )
        except ModuleNotFoundError:
            return _error_result(
                self.provider_name,
                self.model_name,
                path,
                output_path,
                "not_installed: install Mini-Omni in an isolated speech-native benchmark environment",
                started_at,
            )
        except ImportError:
            return _error_result(
                self.provider_name,
                self.model_name,
                path,
                output_path,
                "not_installed: install Mini-Omni in an isolated speech-native benchmark environment",
                started_at,
            )
        except Exception as exc:
            error_prefix = "processing_failed" if self.allow_model_download else "model_not_available"
            return _error_result(
                self.provider_name,
                self.model_name,
                path,
                output_path,
                f"{error_prefix}: {exc}",
                started_at,
            )

    def _load_model(self) -> Any:
        if self.model_loader is not None:
            return self.model_loader(self.model_source, device=self.device)

        mini_omni = _import_mini_omni_module()
        if hasattr(mini_omni, "MiniOmni"):
            return mini_omni.MiniOmni.from_pretrained(self.model_source, device=self.device)
        if hasattr(mini_omni, "load_model"):
            return mini_omni.load_model(self.model_source, device=self.device)
        inference_module = importlib.import_module("mini_omni.inference")
        if hasattr(inference_module, "load_model"):
            return _MiniOmniInferenceRuntime(
                inference_module=inference_module,
                ckpt_dir=_resolve_mini_omni_checkpoint_dir(self.model_source, self.allow_model_download),
                device=self.device,
                allow_model_download=self.allow_model_download,
            )
        raise ImportError("Mini-Omni runtime does not expose MiniOmni.from_pretrained or load_model")


class InteractiveOmniSpeechNativeBenchmarkProvider(_UnavailableSpeechNativeBenchmarkProvider):
    provider_name = "interactive_omni"
    model_name = "InteractiveOmni"
    install_hint = "InteractiveOmni and its pinned runtime dependencies"


class MiniMindOSpeechNativeBenchmarkProvider(_UnavailableSpeechNativeBenchmarkProvider):
    provider_name = "minimind_o"
    model_name = "MiniMind-O"
    install_hint = "MiniMind-O and its pinned runtime dependencies"


def _module_available(module_name: str) -> bool:
    if module_name == "mini_omni":
        config = speech_native_config()
        configured_path = config.get("mini_omni_pythonpath", "")
        if configured_path:
            repo_path = Path(configured_path).expanduser().resolve()
            if (repo_path / "__init__.py").is_file():
                return True
    return importlib.util.find_spec(module_name) is not None


def _resolve_device(value: str) -> str:
    normalized = str(value).strip().lower()
    return normalized if normalized in SUPPORTED_OSS_DEVICES else "cpu"


def _invoke_model(model: Any, audio_path: Path) -> Any:
    if hasattr(model, "transcribe") and callable(model.transcribe):
        return model.transcribe(audio_path)
    candidates = [
        ("process", (str(audio_path),), {}),
        ("process", tuple(), {"audio_path": str(audio_path)}),
        ("generate", tuple(), {"audio_path": str(audio_path)}),
        ("infer", tuple(), {"audio_path": str(audio_path)}),
        ("__call__", (str(audio_path),), {}),
    ]
    for method_name, args, kwargs in candidates:
        method = getattr(model, method_name, None)
        if callable(method):
            try:
                return method(*args, **kwargs)
            except TypeError:
                continue
    raise AttributeError("Mini-Omni runtime does not expose a supported process/generate/infer API")


def _extract_text(value: Any) -> str:
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        for key in (
            "output_text",
            "transcript",
            "text",
            "response_text",
            "assistant_response",
        ):
            resolved = str(value.get(key, "")).strip()
            if resolved:
                return resolved
        return ""
    if isinstance(value, (list, tuple)):
        for item in value:
            resolved = _extract_text(item)
            if resolved:
                return resolved
        return ""
    return str(value or "").strip()


def _error_result(
    provider: str,
    model: str,
    input_path: Path,
    output_path: Path | str | None,
    error: str,
    started_at: float,
) -> dict:
    return provider_result(
        success=False,
        provider=provider,
        model=model,
        input_path=input_path,
        output_audio_path=output_path,
        latency_ms=(perf_counter() - started_at) * 1000,
        error=error,
    )


def _import_mini_omni_module() -> Any:
    config = speech_native_config()
    configured_path = config.get("mini_omni_pythonpath", "")
    if configured_path:
        repo_path = Path(configured_path).expanduser().resolve()
        if repo_path.is_dir():
            if str(repo_path) not in sys.path:
                sys.path.insert(0, str(repo_path))
            if str(repo_path.parent) not in sys.path:
                sys.path.insert(0, str(repo_path.parent))
        try:
            return importlib.import_module("mini_omni")
        except ModuleNotFoundError:
            init_path = repo_path / "__init__.py"
            if init_path.is_file():
                spec = importlib.util.spec_from_file_location(
                    "mini_omni",
                    init_path,
                    submodule_search_locations=[str(repo_path)],
                )
                if spec is None or spec.loader is None:
                    raise
                module = importlib.util.module_from_spec(spec)
                sys.modules["mini_omni"] = module
                spec.loader.exec_module(module)
                return module
            raise
    return importlib.import_module("mini_omni")


def _resolve_mini_omni_checkpoint_dir(model_source: str, allow_download: bool) -> str:
    if model_source != "default":
        return str(Path(model_source).expanduser().resolve())
    default_dir = PROJECT_ROOT / "data" / "models" / "mini_omni_checkpoint"
    if not default_dir.exists() and not allow_download:
        raise FileNotFoundError(
            "Mini-Omni checkpoint not found. Set MINI_OMNI_MODEL to a local checkpoint "
            "directory or enable allow_model_download for an isolated benchmark run."
        )
    return str(default_dir)


class _MiniOmniInferenceRuntime:
    """Thin wrapper around the upstream inference module for ASR-only benchmark replay."""

    def __init__(
        self,
        *,
        inference_module: Any,
        ckpt_dir: str,
        device: str,
        allow_model_download: bool,
    ) -> None:
        self.inference_module = inference_module
        self.ckpt_dir = ckpt_dir
        self.device = device
        checkpoint_path = Path(ckpt_dir)
        model_config = checkpoint_path / "model_config.yaml"
        model_weights = checkpoint_path / "lit_model.pth"
        if allow_model_download and (not model_config.is_file() or not model_weights.is_file()):
            inference_module.download_model(ckpt_dir)
        (
            self.fabric,
            self.model,
            self.text_tokenizer,
            self.snacmodel,
            self.whispermodel,
        ) = inference_module.load_model(ckpt_dir, device)

    def transcribe(self, audio_path: Path | str) -> str:
        resolved_audio_path = self._prepare_audio_path(audio_path)
        mel, leng = self.inference_module.load_audio(str(resolved_audio_path))
        audio_feature, input_ids = self.inference_module.get_input_ids_whisper(
            mel,
            leng,
            self.whispermodel,
            self.device,
            special_token_a=self.inference_module._pad_a,
            special_token_t=self.inference_module._asr,
        )
        return self.inference_module.A1_T1(
            self.fabric,
            audio_feature,
            input_ids,
            leng,
            self.model,
            self.text_tokenizer,
            0,
        ).strip()

    def _prepare_audio_path(self, audio_path: Path | str) -> Path:
        path = Path(audio_path)
        if path.suffix.lower() == ".wav":
            return path

        torchaudio = importlib.import_module("torchaudio")
        soundfile = importlib.import_module("soundfile")
        waveform, sample_rate = torchaudio.load(str(path))
        if waveform.ndim > 1 and waveform.shape[0] > 1:
            waveform = waveform.mean(dim=0, keepdim=True)
        if sample_rate != 16000:
            waveform = torchaudio.functional.resample(waveform, sample_rate, 16000)
            sample_rate = 16000
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as file:
            soundfile.write(file.name, waveform.squeeze(0).cpu().numpy(), sample_rate)
            return Path(file.name)
