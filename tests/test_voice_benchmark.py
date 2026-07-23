from pathlib import Path
from types import SimpleNamespace

import pytest

from src.voice_benchmark.contracts import RESULT_FIELDS
from src.voice_benchmark.factory import (
    build_speech_native_provider,
    build_stt_provider,
    build_tts_provider,
)
from src.voice_benchmark.speech_native_providers import (
    MiniOmniSpeechNativeBenchmarkProvider,
    speech_native_config,
)
from src.voice_benchmark.stt_providers import OpenAISTTBenchmarkProvider
from src.voice_benchmark import stt_providers
from src.voice_benchmark import tts_providers
from src.voice_benchmark.stt_providers import (
    FasterWhisperSTTBenchmarkProvider,
    PhoWhisperSTTBenchmarkProvider,
    oss_stt_config,
)
from src.voice_benchmark.tts_providers import (
    OmniVoiceTTSBenchmarkProvider,
    OpenAITTSBenchmarkProvider,
    oss_tts_config,
)
from src.voice_benchmark.metrics import (
    char_error_rate,
    escalation_recall,
    guardrail_pass_rate,
    intent_accuracy,
    latency_summary,
    word_error_rate,
)


class FakeSTTClient:
    def transcribe(self, audio_path: Path | str) -> dict:
        return {
            "success": True,
            "provider": "fake",
            "model": "fake-stt-model",
            "transcript": "Tôi đang trễ hạn bao nhiêu ngày?",
        }


class FakeTTSClient:
    def synthesize(self, text: str) -> dict:
        return {
            "success": True,
            "provider": "fake",
            "model": "fake-tts-model",
            "audio_bytes": b"fake-audio",
            "speech_text": text,
        }


def _assert_contract(result: dict) -> None:
    assert set(result) == RESULT_FIELDS
    assert isinstance(result["latency_ms"], float)
    assert result["latency_ms"] >= 0


def test_openai_stt_benchmark_adapter_uses_injected_client(tmp_path) -> None:
    audio_path = tmp_path / "synthetic.wav"
    audio_path.write_bytes(b"synthetic-audio")

    result = OpenAISTTBenchmarkProvider(client=FakeSTTClient()).transcribe(audio_path)

    _assert_contract(result)
    assert result["success"] is True
    assert result["provider"] == "openai_stt"
    assert result["model"] == "fake-stt-model"
    assert result["input_path"] == str(audio_path)
    assert result["output_text"] == "Tôi đang trễ hạn bao nhiêu ngày?"
    assert result["output_audio_path"] is None
    assert result["error"] is None


def test_openai_tts_benchmark_adapter_uses_injected_client_and_writes_artifact(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("TTS_PROVIDER", "openai")
    output_path = tmp_path / "synthetic.mp3"

    result = OpenAITTSBenchmarkProvider(client=FakeTTSClient()).synthesize("Dạ, tôi có thể hỗ trợ.", output_path)

    _assert_contract(result)
    assert result["success"] is True
    assert result["provider"] == "openai_tts"
    assert result["model"] == "fake-tts-model"
    assert result["input_path"] is None
    assert result["output_text"] == "Dạ, tôi có thể hỗ trợ."
    assert result["output_audio_path"] == str(output_path)
    assert output_path.read_bytes() == b"fake-audio"
    assert result["error"] is None


@pytest.mark.parametrize(
    ("factory", "provider_name", "method", "kwargs"),
    [
        (build_stt_provider, "voxtral", "transcribe", {"audio_path": "fixture.wav"}),
        (build_tts_provider, "fish_speech", "synthesize", {"text": "Dạ, xin chào."}),
        (build_tts_provider, "viettts", "synthesize", {"text": "Dạ, xin chào."}),
        (build_speech_native_provider, "mini_omni", "process", {"audio_path": "fixture.wav"}),
        (build_speech_native_provider, "interactive_omni", "process", {"audio_path": "fixture.wav"}),
        (build_speech_native_provider, "minimind_o", "process", {"audio_path": "fixture.wav"}),
    ],
)
def test_uninstalled_benchmark_providers_return_safe_contract(factory, provider_name, method, kwargs) -> None:
    result = getattr(factory(provider_name), method)(**kwargs)

    _assert_contract(result)
    assert result["success"] is False
    assert (
        result["error"].startswith("not_installed:")
        or result["error"].startswith("not_installed: TODO:")
        or result["error"].startswith("MODEL_NOT_INSTALLED: TODO:")
    )


def test_factory_rejects_unknown_provider() -> None:
    with pytest.raises(ValueError, match="Unsupported benchmark provider"):
        build_tts_provider("unknown")


def test_word_error_rate_uses_normalized_vietnamese_tokens() -> None:
    assert word_error_rate("Tôi có khoản vay", "tôi có vay") == 0.25
    assert word_error_rate("Tôi có khoản vay", "Tôi có khoản vay") == 0.0


def test_char_error_rate_uses_edit_distance() -> None:
    assert char_error_rate("abc", "adc") == round(1 / 3, 4)
    assert char_error_rate("", "có") == 1.0


def test_benchmark_aggregate_metrics() -> None:
    results = [
        {
            "latency_ms": 100,
            "expected_intent": "sales_offer_inquiry",
            "actual_intent": "sales_offer_inquiry",
            "expected_escalation": "false",
            "actual_escalation": False,
            "guardrail_passed": True,
        },
        {
            "latency_ms": 200,
            "expected_intent": "hardship_claim",
            "actual_intent": "hardship_claim",
            "expected_escalation": "true",
            "actual_escalation": True,
            "guardrail_result": {"passed": True},
        },
    ]

    assert latency_summary(results) == {
        "count": 2,
        "min_ms": 100.0,
        "p50_ms": 150.0,
        "p95_ms": 195.0,
        "max_ms": 200.0,
        "mean_ms": 150.0,
    }
    assert intent_accuracy(results) == 100.0
    assert escalation_recall(results) == 100.0
    assert guardrail_pass_rate(results) == 100.0


def test_phowhisper_adapter_uses_injected_transcriber_without_model_download(tmp_path) -> None:
    audio_path = tmp_path / "fixture.wav"
    audio_path.write_bytes(b"synthetic-audio")
    provider = PhoWhisperSTTBenchmarkProvider(
        model="vinai/PhoWhisper-small",
        device="cpu",
        transcriber=lambda _: {"text": "Tôi muốn nói chuyện với nhân viên."},
    )

    result = provider.transcribe(audio_path)

    _assert_contract(result)
    assert result["success"] is True
    assert result["provider"] == "phowhisper"
    assert result["output_text"] == "Tôi muốn nói chuyện với nhân viên."
    assert result["error"] is None


def test_faster_whisper_adapter_uses_injected_model_factory_without_model_download(tmp_path) -> None:
    audio_path = tmp_path / "fixture.wav"
    audio_path.write_bytes(b"synthetic-audio")
    captured = {}

    class FakeModel:
        def transcribe(self, audio, **kwargs):
            captured["audio"] = audio
            captured["kwargs"] = kwargs
            return [SimpleNamespace(text=" Tôi đang trễ hạn bao nhiêu ngày? ")], SimpleNamespace()

    def model_factory(model, **kwargs):
        captured["model"] = model
        captured["factory_kwargs"] = kwargs
        return FakeModel()

    provider = FasterWhisperSTTBenchmarkProvider(
        model="small",
        device="cpu",
        model_factory=model_factory,
    )
    result = provider.transcribe(audio_path)

    _assert_contract(result)
    assert result["success"] is True
    assert result["provider"] == "faster_whisper"
    assert result["output_text"] == "Tôi đang trễ hạn bao nhiêu ngày?"
    assert captured["factory_kwargs"]["local_files_only"] is True
    assert captured["kwargs"]["language"] == "vi"


def test_oss_stt_returns_not_installed_when_optional_runtime_is_missing(tmp_path, monkeypatch) -> None:
    audio_path = tmp_path / "fixture.wav"
    audio_path.write_bytes(b"synthetic-audio")

    def raise_module_not_found(_):
        raise ModuleNotFoundError

    monkeypatch.setattr(stt_providers.importlib, "import_module", raise_module_not_found)
    result = PhoWhisperSTTBenchmarkProvider().transcribe(audio_path)

    _assert_contract(result)
    assert result["success"] is False
    assert result["error"].startswith("not_installed:")


def test_mini_omni_adapter_uses_injected_processor_without_runtime_install(tmp_path) -> None:
    audio_path = tmp_path / "fixture.wav"
    audio_path.write_bytes(b"synthetic-audio")
    provider = MiniOmniSpeechNativeBenchmarkProvider(
        processor=lambda _: {"transcript": "Tôi muốn gặp nhân viên hỗ trợ."}
    )

    result = provider.process(audio_path)

    _assert_contract(result)
    assert result["success"] is True
    assert result["provider"] == "mini_omni"
    assert result["output_text"] == "Tôi muốn gặp nhân viên hỗ trợ."
    assert result["error"] is None


def test_mini_omni_adapter_returns_not_installed_when_runtime_is_missing(tmp_path, monkeypatch) -> None:
    audio_path = tmp_path / "fixture.wav"
    audio_path.write_bytes(b"synthetic-audio")
    monkeypatch.setattr("src.voice_benchmark.speech_native_providers._module_available", lambda _: False)

    result = MiniOmniSpeechNativeBenchmarkProvider().process(audio_path)

    _assert_contract(result)
    assert result["success"] is False
    assert result["error"].startswith("not_installed:")


def test_speech_native_config_defaults(monkeypatch) -> None:
    monkeypatch.delenv("OSS_SPEECH_NATIVE_DEVICE", raising=False)
    monkeypatch.delenv("MINI_OMNI_MODEL", raising=False)

    config = speech_native_config()

    assert config["device"] == "cpu"
    assert config["mini_omni_model"] == "default"


def test_oss_stt_config_reads_optional_model_and_device(monkeypatch) -> None:
    monkeypatch.setenv("OSS_STT_DEVICE", "cuda")
    monkeypatch.setenv("PHOWHISPER_MODEL", "custom/phowhisper")
    monkeypatch.setenv("FASTER_WHISPER_MODEL", "medium")

    config = oss_stt_config()

    assert config == {
        "device": "cuda",
        "phowhisper_model": "custom/phowhisper",
        "faster_whisper_model": "medium",
    }


def test_oss_stt_install_status_uses_import_only_checks(monkeypatch) -> None:
    monkeypatch.setattr(stt_providers, "_module_available", lambda name: name in {"transformers", "torch"})

    status = stt_providers.oss_stt_install_status()

    assert status["phowhisper"]["installed"] is True
    assert status["faster_whisper"]["installed"] is False


def test_omnivoice_adapter_uses_injected_generator_and_writes_wav(tmp_path) -> None:
    output_path = tmp_path / "synthetic.wav"
    captured = {}

    def audio_writer(path, audio, sample_rate):
        captured.update({"path": path, "audio": audio, "sample_rate": sample_rate})
        Path(path).write_bytes(b"synthetic-wav")

    provider = OmniVoiceTTSBenchmarkProvider(
        model=str(tmp_path),
        generator=lambda text: [[0.1, -0.1]],
        audio_writer=audio_writer,
    )
    result = provider.synthesize("Dạ, tôi có thể hỗ trợ.", output_path)

    _assert_contract(result)
    assert result["success"] is True
    assert result["provider"] == "omnivoice"
    assert result["output_audio_path"] == str(output_path)
    assert output_path.read_bytes() == b"synthetic-wav"
    assert captured["audio"] == [0.1, -0.1]
    assert captured["sample_rate"] == 24000


def test_omnivoice_returns_not_installed_without_optional_runtime(monkeypatch) -> None:
    monkeypatch.setattr(tts_providers, "_module_available", lambda _: False)

    result = OmniVoiceTTSBenchmarkProvider().synthesize("Dạ, xin chào.")

    _assert_contract(result)
    assert result["success"] is False
    assert result["error"].startswith("not_installed:")


def test_oss_tts_config_and_install_status(monkeypatch) -> None:
    monkeypatch.setenv("OSS_TTS_DEVICE", "mps")
    monkeypatch.setenv("OMNIVOICE_MODEL", "/models/omnivoice")
    monkeypatch.setattr(tts_providers, "_module_available", lambda name: name in {"omnivoice", "soundfile"})

    assert oss_tts_config() == {"device": "mps", "omnivoice_model": "/models/omnivoice"}
    assert tts_providers.oss_tts_install_status()["omnivoice"] == {
        "installed": True,
        "model": "/models/omnivoice",
        "device": "mps",
    }
