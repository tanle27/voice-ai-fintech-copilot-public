"""OpenAI STT/TTS baseline runner for the synthetic v1.1 voice benchmark."""

from __future__ import annotations

import csv
import shutil
from pathlib import Path
from typing import Callable

from src.conversation import states
from src.conversation.orchestrator import handle_user_message
from src.voice_benchmark.metrics import (
    char_error_rate,
    escalation_recall,
    guardrail_pass_rate,
    intent_accuracy,
    latency_summary,
    word_error_rate,
)
from src.voice_benchmark.stt_providers import OpenAISTTBenchmarkProvider
from src.voice_benchmark.base import TTSBenchmarkProvider
from src.voice_benchmark.tts_providers import OpenAITTSBenchmarkProvider


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CASES_PATH = PROJECT_ROOT / "data/voice_benchmark/voice_test_cases.csv"
DEFAULT_REFERENCES_PATH = PROJECT_ROOT / "data/voice_benchmark/reference_transcripts.csv"
DEFAULT_AUDIO_DIR = PROJECT_ROOT / "data/voice_benchmark/audio_samples"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "data/outputs"
DEFAULT_TTS_OUTPUT_DIR = DEFAULT_OUTPUT_DIR / "voice_benchmark_audio"
RESULTS_FILENAME = "voice_benchmark_results.csv"
SUMMARY_FILENAME = "voice_benchmark_summary.csv"
TTS_RESULTS_FILENAME = "voice_tts_benchmark_results.csv"
TTS_SUMMARY_FILENAME = "voice_tts_benchmark_summary.csv"
DEFAULT_TTS_BENCHMARK_OUTPUT_DIR = DEFAULT_OUTPUT_DIR / "voice_tts_benchmark_audio"
DEFAULT_CUSTOMER_ID = "CUST_0001"
SUPPORTED_AUDIO_SUFFIXES = (".wav", ".mp3", ".m4a", ".webm")


def run_openai_baseline(
    *,
    cases_path: Path | str = DEFAULT_CASES_PATH,
    references_path: Path | str = DEFAULT_REFERENCES_PATH,
    audio_dir: Path | str = DEFAULT_AUDIO_DIR,
    tts_output_dir: Path | str = DEFAULT_TTS_OUTPUT_DIR,
    stt_provider: OpenAISTTBenchmarkProvider | None = None,
    tts_provider: OpenAITTSBenchmarkProvider | None = None,
    copilot_fn: Callable[..., dict] = handle_user_message,
) -> tuple[list[dict], dict]:
    """Run the OpenAI voice baseline against synthetic benchmark fixtures.

    TTS runs for every approved synthetic text case. STT and the downstream
    copilot run only when a case-matched audio fixture is present locally.
    """
    cases = _read_csv(cases_path)
    references = {row["case_id"]: row["reference_transcript"] for row in _read_csv(references_path)}
    audio_root = Path(audio_dir)
    tts_root = Path(tts_output_dir)
    active_stt = stt_provider or OpenAISTTBenchmarkProvider()
    active_tts = tts_provider or OpenAITTSBenchmarkProvider()

    results: list[dict] = []
    successful_stt: list[dict] = []
    copilot_rows: list[dict] = []
    for case in cases:
        case_id = case["case_id"]
        tts_result = active_tts.synthesize(case["input_text"], tts_root / f"{case_id}.mp3")
        audio_path = _find_audio_fixture(audio_root, case_id)
        row = _base_result_row(case, tts_result, audio_path)

        if audio_path is None:
            row["stt_status"] = "missing_audio"
            row["copilot_status"] = "skipped_missing_audio"
            row["status"] = "skipped_missing_audio"
            row["error"] = _join_errors(row["tts_error"], "missing_audio")
            _finalize_display_fields(row)
            results.append(row)
            continue

        stt_result = active_stt.transcribe(audio_path)
        _add_stt_result(row, stt_result, references.get(case_id, ""))
        if not stt_result.get("success"):
            row["copilot_status"] = "skipped_stt_failed"
            row["status"] = "failed_stt"
            row["error"] = _join_errors(row["tts_error"], row["stt_error"])
            _finalize_display_fields(row)
            results.append(row)
            continue

        successful_stt.append(row)
        _add_copilot_result(row, case, str(stt_result.get("output_text") or ""), copilot_fn)
        if row["copilot_status"] == "failed":
            row["status"] = "failed_copilot"
        elif row["tts_status"] == "failed":
            row["status"] = "failed_tts"
        else:
            row["status"] = "completed"
        row["error"] = _join_errors(row["tts_error"], row["stt_error"], row["copilot_error"])
        _finalize_display_fields(row)
        copilot_rows.append(row)
        results.append(row)

    return results, _summary(results, successful_stt, copilot_rows)


def run_and_save_openai_baseline(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    **kwargs,
) -> tuple[list[dict], dict]:
    """Run the baseline and write reproducible CSV outputs for the dashboard."""
    output_root = Path(output_dir)
    kwargs.setdefault("tts_output_dir", output_root / "voice_benchmark_audio")
    results, summary = run_openai_baseline(**kwargs)
    output_root.mkdir(parents=True, exist_ok=True)
    _write_csv(output_root / RESULTS_FILENAME, results)
    _write_csv(output_root / SUMMARY_FILENAME, [summary])
    return results, summary


def run_tts_benchmark(
    *,
    cases_path: Path | str = DEFAULT_CASES_PATH,
    tts_output_dir: Path | str = DEFAULT_TTS_BENCHMARK_OUTPUT_DIR,
    tts_provider: TTSBenchmarkProvider | None = None,
) -> tuple[list[dict], dict]:
    """Generate TTS-only benchmark artifacts from approved Vietnamese text cases."""
    cases = _read_csv(cases_path)
    active_tts = tts_provider or OpenAITTSBenchmarkProvider()
    provider_name = getattr(active_tts, "provider_name", "tts")
    suffix = getattr(active_tts, "output_suffix", ".wav")
    if suffix not in SUPPORTED_AUDIO_SUFFIXES:
        suffix = ".wav"

    output_root = Path(tts_output_dir) / _safe_path_segment(provider_name)
    results: list[dict] = []
    for case in cases:
        output_path = output_root / f"{case['case_id']}{suffix}"
        result = active_tts.synthesize(case["input_text"], output_path)
        results.append(
            {
                "case_id": case["case_id"],
                "category": case["category"],
                "language": case["language"],
                "input_text": case["input_text"],
                "tts_provider": result.get("provider") or provider_name,
                "tts_model": result.get("model") or "",
                "output_audio_path": result.get("output_audio_path") or "",
                "latency_ms": result.get("latency_ms", 0.0),
                "status": "completed" if result.get("success") else "failed_tts",
                "error": result.get("error") or "",
            }
        )
    return results, _tts_summary(results)


def run_and_save_tts_benchmark(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    **kwargs,
) -> tuple[list[dict], dict]:
    """Run a TTS-only benchmark and save separate provider-neutral CSV outputs."""
    output_root = Path(output_dir)
    kwargs.setdefault("tts_output_dir", output_root / "voice_tts_benchmark_audio")
    results, summary = run_tts_benchmark(**kwargs)
    output_root.mkdir(parents=True, exist_ok=True)
    _write_csv(output_root / TTS_RESULTS_FILENAME, results)
    _write_csv(output_root / TTS_SUMMARY_FILENAME, [summary])
    return results, summary


def load_saved_benchmark(output_dir: Path | str = DEFAULT_OUTPUT_DIR) -> tuple[list[dict], dict]:
    """Load saved benchmark CSVs without triggering an API call."""
    output_root = Path(output_dir)
    results_path = output_root / RESULTS_FILENAME
    summary_path = output_root / SUMMARY_FILENAME
    results = _read_csv(results_path) if results_path.is_file() else []
    summary_rows = _read_csv(summary_path) if summary_path.is_file() else []
    return results, summary_rows[0] if summary_rows else {}


def load_saved_tts_benchmark(output_dir: Path | str = DEFAULT_OUTPUT_DIR) -> tuple[list[dict], dict]:
    """Load saved TTS-only benchmark outputs without running a provider."""
    output_root = Path(output_dir)
    results_path = output_root / TTS_RESULTS_FILENAME
    summary_path = output_root / TTS_SUMMARY_FILENAME
    results = _read_csv(results_path) if results_path.is_file() else []
    summary_rows = _read_csv(summary_path) if summary_path.is_file() else []
    return results, summary_rows[0] if summary_rows else {}


def clear_benchmark_outputs(output_dir: Path | str = DEFAULT_OUTPUT_DIR) -> list[str]:
    """Remove generated benchmark reports and audio artifacts, leaving fixtures intact."""
    output_root = Path(output_dir)
    removed: list[str] = []
    for path in [output_root / RESULTS_FILENAME, output_root / SUMMARY_FILENAME]:
        if path.is_file():
            path.unlink()
            removed.append(str(path))
    audio_dir = output_root / "voice_benchmark_audio"
    if audio_dir.is_dir():
        for path in audio_dir.iterdir():
            if path.is_file():
                path.unlink()
                removed.append(str(path))
        if not any(audio_dir.iterdir()):
            audio_dir.rmdir()
    return removed


def clear_tts_benchmark_outputs(output_dir: Path | str = DEFAULT_OUTPUT_DIR) -> list[str]:
    """Remove generated TTS-only reports and audio without touching STT fixtures."""
    output_root = Path(output_dir)
    removed: list[str] = []
    for path in [output_root / TTS_RESULTS_FILENAME, output_root / TTS_SUMMARY_FILENAME]:
        if path.is_file():
            path.unlink()
            removed.append(str(path))
    audio_dir = output_root / "voice_tts_benchmark_audio"
    if audio_dir.is_dir():
        for path in audio_dir.rglob("*"):
            if path.is_file():
                path.unlink()
                removed.append(str(path))
        for path in sorted(audio_dir.rglob("*"), reverse=True):
            if path.is_dir() and not any(path.iterdir()):
                path.rmdir()
        if not any(audio_dir.iterdir()):
            audio_dir.rmdir()
    return removed


def promote_generated_tts_fixtures(
    source_dir: Path | str = DEFAULT_TTS_OUTPUT_DIR,
    audio_dir: Path | str = DEFAULT_AUDIO_DIR,
    overwrite: bool = False,
) -> dict:
    """Copy generated synthetic TTS audio into the STT fixture directory.

    These fixtures validate the STT-to-copilot pipeline only. They do not
    represent a human-accent or noisy-audio ASR benchmark.
    """
    source_root = Path(source_dir)
    target_root = Path(audio_dir)
    copied: list[str] = []
    skipped: list[str] = []
    if not source_root.is_dir():
        return {"copied": copied, "skipped": skipped, "error": "generated_tts_audio_not_found"}

    target_root.mkdir(parents=True, exist_ok=True)
    for source_path in sorted(source_root.glob("VBC_*.mp3")):
        target_path = target_root / source_path.name
        if target_path.exists() and not overwrite:
            skipped.append(str(target_path))
            continue
        shutil.copy2(source_path, target_path)
        copied.append(str(target_path))
    return {"copied": copied, "skipped": skipped, "error": None}


def _base_result_row(case: dict, tts_result: dict, audio_path: Path | None) -> dict:
    return {
        "case_id": case["case_id"],
        "category": case["category"],
        "language": case["language"],
        "accent": case["accent"],
        "input_text": case["input_text"],
        "audio_fixture_path": str(audio_path) if audio_path else "",
        "expected_intent": case["expected_intent"],
        "expected_state": case["expected_state"],
        "expected_escalation": _as_bool(case["expected_escalation"]),
        "expected_risk_type": case["expected_risk_type"],
        "tts_status": "success" if tts_result.get("success") else "failed",
        "tts_provider": tts_result.get("provider"),
        "tts_model": tts_result.get("model"),
        "tts_output_audio_path": tts_result.get("output_audio_path"),
        "tts_latency_ms": tts_result.get("latency_ms", 0.0),
        "tts_error": tts_result.get("error") or "",
        "stt_status": "not_run",
        "stt_provider": "",
        "stt_model": "",
        "stt_latency_ms": 0.0,
        "stt_error": "",
        "reference_transcript": "",
        "transcript": "",
        "word_error_rate": "",
        "char_error_rate": "",
        "copilot_status": "not_run",
        "actual_intent": "",
        "actual_state": "",
        "actual_escalation": "",
        "actual_risk_types": "",
        "guardrail_passed": "",
        "copilot_error": "",
        "provider": tts_result.get("provider") or "",
        "model": tts_result.get("model") or "",
        "assistant_response": "",
        "latency_ms": tts_result.get("latency_ms", 0.0),
        "status": "pending" if tts_result.get("success") else "failed_tts",
        "error": tts_result.get("error") or "",
    }


def _add_stt_result(row: dict, stt_result: dict, reference: str) -> None:
    row.update(
        {
            "stt_status": "success" if stt_result.get("success") else "failed",
            "stt_provider": stt_result.get("provider") or "",
            "stt_model": stt_result.get("model") or "",
            "stt_latency_ms": stt_result.get("latency_ms", 0.0),
            "stt_error": stt_result.get("error") or "",
            "reference_transcript": reference,
            "transcript": stt_result.get("output_text") or "",
        }
    )
    if stt_result.get("success") and reference:
        row["word_error_rate"] = word_error_rate(reference, row["transcript"])
        row["char_error_rate"] = char_error_rate(reference, row["transcript"])


def _add_copilot_result(row: dict, case: dict, transcript: str, copilot_fn: Callable[..., dict]) -> None:
    try:
        trace = copilot_fn(
            conversation_id=f"BENCH_{case['case_id']}",
            customer_id=DEFAULT_CUSTOMER_ID,
            user_message=transcript,
            current_state=_initial_state_for_case(case["expected_intent"]),
            conversation_history=[],
            memory=None,
        )
        risk_result = trace.get("risk_result") or {}
        current_state = trace.get("current_state") or ""
        actual_escalation = bool(trace.get("escalation_ticket")) or current_state == states.HUMAN_ESCALATION
        row.update(
            {
                "copilot_status": "success",
                "actual_intent": (trace.get("intent_result") or {}).get("intent") or "",
                "actual_state": current_state,
                "actual_escalation": actual_escalation,
                "actual_risk_types": "|".join(risk_result.get("risk_types") or []),
                "guardrail_passed": bool((trace.get("guardrail_result") or {}).get("passed")),
                "assistant_response": trace.get("assistant_response") or "",
            }
        )
    except Exception as exc:
        row["copilot_status"] = "failed"
        row["copilot_error"] = str(exc)


def _summary(results: list[dict], successful_stt: list[dict], copilot_rows: list[dict]) -> dict:
    tts_rows = [
        {"latency_ms": row["tts_latency_ms"]}
        for row in results
        if row["tts_status"] == "success"
    ]
    stt_rows = [
        {"latency_ms": row["stt_latency_ms"]}
        for row in successful_stt
    ]
    audio_available = sum(1 for row in results if row["stt_status"] != "missing_audio")
    stt_failures = sum(1 for row in results if row["stt_status"] == "failed")
    wer_values = [float(row["word_error_rate"]) for row in successful_stt if row["word_error_rate"] != ""]
    cer_values = [float(row["char_error_rate"]) for row in successful_stt if row["char_error_rate"] != ""]
    summary = {
        "total_cases": len(results),
        "completed_case_count": sum(1 for row in results if row["status"] == "completed"),
        "skipped_case_count": sum(1 for row in results if row["status"].startswith("skipped_")),
        "tts_success_count": sum(1 for row in results if row["tts_status"] == "success"),
        "tts_success_rate": _percentage(sum(1 for row in results if row["tts_status"] == "success"), len(results)),
        "stt_audio_available_count": audio_available,
        "stt_missing_audio_count": sum(1 for row in results if row["stt_status"] == "missing_audio"),
        "stt_success_count": len(successful_stt),
        "stt_failure_count": stt_failures,
        "stt_success_rate": _percentage(len(successful_stt), audio_available),
        "average_word_error_rate": _average(wer_values),
        "average_char_error_rate": _average(cer_values),
        "copilot_case_count": len(copilot_rows),
        "copilot_intent_accuracy": intent_accuracy(copilot_rows),
        "copilot_escalation_recall": escalation_recall(copilot_rows),
        "copilot_guardrail_pass_rate": guardrail_pass_rate(copilot_rows),
        "average_latency_ms": _average(
            [float(row["latency_ms"]) for row in results if _is_number(row.get("latency_ms"))]
        ),
    }
    summary.update({f"tts_{key}": value for key, value in latency_summary(tts_rows).items()})
    summary.update({f"stt_{key}": value for key, value in latency_summary(stt_rows).items()})
    return summary


def _tts_summary(results: list[dict]) -> dict:
    successful_rows = [row for row in results if row["status"] == "completed"]
    latency = latency_summary(successful_rows)
    summary = {
        "total_cases": len(results),
        "completed_case_count": len(successful_rows),
        "failed_case_count": sum(1 for row in results if row["status"] == "failed_tts"),
        "tts_success_count": len(successful_rows),
        "tts_success_rate": _percentage(len(successful_rows), len(results)),
        "average_latency_ms": latency["mean_ms"],
    }
    summary.update({f"tts_{key}": value for key, value in latency.items()})
    return summary


def _find_audio_fixture(audio_dir: Path, case_id: str) -> Path | None:
    for suffix in SUPPORTED_AUDIO_SUFFIXES:
        candidate = audio_dir / f"{case_id}{suffix}"
        if candidate.is_file():
            return candidate
    return None


def _initial_state_for_case(expected_intent: str) -> str:
    if expected_intent == "offer_terms_query":
        return states.ELIGIBILITY_CHECK
    if expected_intent == "payment_commitment":
        return states.REASON_COLLECTION
    return states.START


def _read_csv(path: Path | str) -> list[dict]:
    with Path(path).open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _finalize_display_fields(row: dict) -> None:
    providers = [value for value in [row.get("stt_provider"), row.get("tts_provider")] if value]
    models = [value for value in [row.get("stt_model"), row.get("tts_model")] if value]
    row["provider"] = " + ".join(providers)
    row["model"] = " + ".join(models)
    row["latency_ms"] = round(float(row.get("tts_latency_ms", 0.0)) + float(row.get("stt_latency_ms", 0.0)), 3)


def _join_errors(*errors: str) -> str:
    return "; ".join(str(error) for error in errors if error)


def _as_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes"}


def _percentage(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return round((numerator / denominator) * 100, 2)


def _average(values: list[float]) -> float:
    if not values:
        return 0.0
    return round(sum(values) / len(values), 4)


def _is_number(value: object) -> bool:
    try:
        float(value)
        return True
    except (TypeError, ValueError):
        return False


def _safe_path_segment(value: str) -> str:
    return "".join(character if character.isalnum() or character in {"-", "_"} else "_" for character in value)
