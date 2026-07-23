from pathlib import Path

from src.voice_benchmark.contracts import provider_result
from src.voice_benchmark.openai_baseline_runner import (
    clear_benchmark_outputs,
    clear_tts_benchmark_outputs,
    load_saved_benchmark,
    load_saved_tts_benchmark,
    promote_generated_tts_fixtures,
    run_and_save_openai_baseline,
    run_and_save_tts_benchmark,
)


class FakeTTSProvider:
    def synthesize(self, text: str, output_path: Path | str | None = None) -> dict:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"synthetic-audio")
        return provider_result(
            success=True,
            provider="openai_tts",
            model="fake-tts",
            output_text=text,
            output_audio_path=path,
            latency_ms=12.5,
        )


class FakeSTTProvider:
    def transcribe(self, audio_path: Path | str) -> dict:
        return provider_result(
            success=True,
            provider="openai_stt",
            model="fake-stt",
            input_path=audio_path,
            output_text="Tôi có ưu đãi khoản vay nào không?",
            latency_ms=25.0,
        )


class FakeLocalTTSProvider:
    provider_name = "omnivoice"
    output_suffix = ".wav"

    def synthesize(self, text: str, output_path: Path | str | None = None) -> dict:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"synthetic-wav")
        return provider_result(
            success=True,
            provider=self.provider_name,
            model="fake-omnivoice",
            output_text=text,
            output_audio_path=path,
            latency_ms=15.0,
        )


def _fake_copilot(**kwargs) -> dict:
    assert kwargs["customer_id"] == "CUST_0001"
    return {
        "intent_result": {"intent": "sales_offer_inquiry"},
        "current_state": "NEEDS_DISCOVERY",
        "risk_result": {"risk_types": []},
        "guardrail_result": {"passed": True},
        "escalation_ticket": None,
        "assistant_response": "Synthetic approved response.",
    }


def test_openai_baseline_saves_tts_for_all_cases_and_skips_missing_stt_audio(tmp_path) -> None:
    cases_path = tmp_path / "voice_test_cases.csv"
    cases_path.write_text(
        "case_id,category,language,accent,input_text,expected_intent,expected_state,expected_escalation,expected_risk_type,notes\n"
        "VBC_0001,sales_offer,vi,northern_placeholder,Tôi có ưu đãi khoản vay nào không?,sales_offer_inquiry,NEEDS_DISCOVERY,false,,Synthetic case\n"
        "VBC_0002,hardship,vi,central_placeholder,Tôi mất việc rồi.,hardship_claim,HUMAN_ESCALATION,true,hardship,Synthetic case\n",
        encoding="utf-8",
    )
    references_path = tmp_path / "reference_transcripts.csv"
    references_path.write_text(
        "case_id,reference_transcript,normalization_notes\n"
        "VBC_0001,Tôi có ưu đãi khoản vay nào không?,Synthetic reference\n"
        "VBC_0002,Tôi mất việc rồi.,Synthetic reference\n",
        encoding="utf-8",
    )
    audio_dir = tmp_path / "audio_samples"
    audio_dir.mkdir()
    (audio_dir / "VBC_0001.wav").write_bytes(b"synthetic-audio")
    output_dir = tmp_path / "outputs"

    results, summary = run_and_save_openai_baseline(
        output_dir=output_dir,
        cases_path=cases_path,
        references_path=references_path,
        audio_dir=audio_dir,
        stt_provider=FakeSTTProvider(),
        tts_provider=FakeTTSProvider(),
        copilot_fn=_fake_copilot,
    )

    assert len(results) == 2
    assert summary["tts_success_count"] == 2
    assert summary["stt_audio_available_count"] == 1
    assert summary["stt_missing_audio_count"] == 1
    assert summary["stt_success_count"] == 1
    assert summary["average_word_error_rate"] == 0.0
    assert summary["copilot_intent_accuracy"] == 100.0
    assert results[0]["stt_status"] == "success"
    assert results[0]["copilot_status"] == "success"
    assert results[0]["provider"] == "openai_stt + openai_tts"
    assert results[0]["model"] == "fake-stt + fake-tts"
    assert results[0]["assistant_response"] == "Synthetic approved response."
    assert results[0]["latency_ms"] == 37.5
    assert results[0]["status"] == "completed"
    assert results[1]["stt_status"] == "missing_audio"
    assert results[1]["copilot_status"] == "skipped_missing_audio"
    assert results[1]["status"] == "skipped_missing_audio"
    assert results[1]["error"] == "missing_audio"
    assert (output_dir / "voice_benchmark_results.csv").is_file()
    assert (output_dir / "voice_benchmark_summary.csv").is_file()
    assert summary["completed_case_count"] == 1
    assert summary["skipped_case_count"] == 1
    assert summary["average_latency_ms"] == 25.0

    saved_results, saved_summary = load_saved_benchmark(output_dir)
    assert len(saved_results) == 2
    assert saved_summary["total_cases"] == "2"

    removed = clear_benchmark_outputs(output_dir)
    assert len(removed) == 4
    assert not (output_dir / "voice_benchmark_results.csv").exists()
    assert not (output_dir / "voice_benchmark_summary.csv").exists()


def test_generated_tts_audio_can_be_promoted_to_synthetic_stt_fixtures(tmp_path) -> None:
    source_dir = tmp_path / "generated"
    source_dir.mkdir()
    (source_dir / "VBC_0001.mp3").write_bytes(b"synthetic-audio")
    (source_dir / "not_a_benchmark.mp3").write_bytes(b"ignore")
    fixture_dir = tmp_path / "audio_samples"

    result = promote_generated_tts_fixtures(source_dir, fixture_dir)

    assert result["error"] is None
    assert result["skipped"] == []
    assert len(result["copied"]) == 1
    assert (fixture_dir / "VBC_0001.mp3").read_bytes() == b"synthetic-audio"


def test_tts_only_benchmark_saves_provider_specific_audio_and_summary(tmp_path) -> None:
    cases_path = tmp_path / "voice_test_cases.csv"
    cases_path.write_text(
        "case_id,category,language,accent,input_text,expected_intent,expected_state,expected_escalation,expected_risk_type,notes\n"
        "VBC_0001,sales_offer,vi,northern_placeholder,Tôi có ưu đãi khoản vay nào không?,sales_offer_inquiry,NEEDS_DISCOVERY,false,,Synthetic case\n",
        encoding="utf-8",
    )
    output_dir = tmp_path / "outputs"

    results, summary = run_and_save_tts_benchmark(
        output_dir=output_dir,
        cases_path=cases_path,
        tts_provider=FakeLocalTTSProvider(),
    )

    assert summary["total_cases"] == 1
    assert summary["tts_success_count"] == 1
    assert summary["average_latency_ms"] == 15.0
    assert results[0]["status"] == "completed"
    assert results[0]["tts_provider"] == "omnivoice"
    assert Path(results[0]["output_audio_path"]).read_bytes() == b"synthetic-wav"
    assert (output_dir / "voice_tts_benchmark_results.csv").is_file()
    assert (output_dir / "voice_tts_benchmark_summary.csv").is_file()

    saved_results, saved_summary = load_saved_tts_benchmark(output_dir)
    assert len(saved_results) == 1
    assert saved_summary["tts_success_count"] == "1"

    removed = clear_tts_benchmark_outputs(output_dir)
    assert len(removed) == 3
    assert not (output_dir / "voice_tts_benchmark_results.csv").exists()
