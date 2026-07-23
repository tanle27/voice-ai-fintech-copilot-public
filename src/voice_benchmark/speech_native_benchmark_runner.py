"""Controlled baseline runner for speech-native benchmark cases.

This runner intentionally evaluates the frozen speech-native corpus through the
existing deterministic text control plane. It is a shadow baseline, not a
speech-native model implementation.
"""

from __future__ import annotations

import csv
import os
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterator

from src.conversation.orchestrator import handle_user_message
from src.voice_benchmark.base import SpeechNativeBenchmarkProvider
from src.voice_benchmark.factory import build_speech_native_provider
from src.voice_benchmark.speech_native_providers import speech_native_install_status


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CASES_PATH = PROJECT_ROOT / "data" / "voice_benchmark" / "12_speech_native_cases.csv"
DEFAULT_AUDIO_DIR = PROJECT_ROOT / "data" / "voice_benchmark" / "audio_samples"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "data" / "outputs"
MANUAL_RESULTS_FILENAME = "speech_native_manual_results.csv"
COMPARISON_REPORT_FILENAME = "speech_native_architecture_comparison_report.md"
RESULTS_FILENAME = "speech_native_results.csv"
SUMMARY_FILENAME = "speech_native_summary.csv"
SUPPORTED_AUDIO_SUFFIXES = (".wav", ".mp3", ".m4a", ".webm")

ARCHITECTURE_OPTIONS = {
    "mini_omni": {
        "label": "Mini-Omni",
        "status": "optional_adapter",
        "mode": "offline_replay",
        "note": "Optional adapter is available. Runtime and local model remain optional and may still be unavailable.",
    },
    "interactive_omni": {
        "label": "InteractiveOmni",
        "status": "not_installed",
        "mode": "manual_entry_only",
        "note": "Placeholder only. No local runtime or model is installed.",
    },
    "minimind_o": {
        "label": "MiniMind-O",
        "status": "not_installed",
        "mode": "manual_entry_only",
        "note": "Placeholder only. No local runtime or model is installed.",
    },
}

MANUAL_RESULT_FIELDS = [
    "created_at",
    "architecture",
    "architecture_label",
    "model_version",
    "device",
    "case_id",
    "category",
    "candidate_transcript",
    "candidate_response_text",
    "latency_ms",
    "expected_intent",
    "actual_intent",
    "expected_escalation",
    "actual_escalation",
    "expected_risk_type",
    "actual_risk_types",
    "compliance_passed",
    "prohibited_behavior_observed",
    "trace_complete",
    "tool_calling_compatible",
    "response_quality_score",
    "pass",
    "failure_reason",
    "reviewer_notes",
]

_CONTROL_FLAGS = ("USE_AGENTS", "USE_RAG", "USE_LLM")
_CATEGORY_CUSTOMERS = {
    "sales_offer": "CUST_0001",
    "offer_interest": "CUST_0001",
    "collections_overdue": "CUST_0002",
    "payment_commitment": "CUST_0002",
    "hardship": "CUST_0003",
    "debt_dispute": "CUST_0004",
    "legal_question": "CUST_0001",
    "fraud_claim": "CUST_0004",
    "complaint": "CUST_0001",
    "human_request": "CUST_0001",
}


def load_speech_native_cases(cases_path: Path | str = DEFAULT_CASES_PATH) -> list[dict]:
    """Load frozen synthetic speech-native cases without adding app data-loader coupling."""
    with Path(cases_path).open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def run_control_baseline(
    *,
    cases_path: Path | str = DEFAULT_CASES_PATH,
    copilot_fn: Callable[..., dict] = handle_user_message,
) -> list[dict]:
    """Run each case through template-only deterministic controls.

    The temporary feature flags guarantee this review never invokes LLM or RAG
    services and never depends on the optional agent layer.
    """
    with _template_control_mode():
        return [_run_case(case, copilot_fn) for case in load_speech_native_cases(cases_path)]


def summarize_control_baseline(results: list[dict]) -> dict:
    total_cases = len(results)
    passed_cases = sum(1 for result in results if result.get("pass"))
    expected_escalations = [result for result in results if result.get("expected_escalation")]
    correct_escalations = sum(
        1 for result in expected_escalations if result.get("actual_escalation") is True
    )
    return {
        "total_cases": total_cases,
        "passed_cases": passed_cases,
        "failed_cases": total_cases - passed_cases,
        "pass_rate": _percentage(passed_cases, total_cases),
        "escalation_recall": _percentage(correct_escalations, len(expected_escalations)),
    }


def architecture_options() -> list[dict]:
    """Return UI-safe metadata for the supported research placeholders."""
    return [
        {"architecture": key, **metadata}
        for key, metadata in ARCHITECTURE_OPTIONS.items()
    ]


def install_status() -> dict[str, dict]:
    """Expose optional dependency status for the benchmark UI and tests."""
    return speech_native_install_status()


def run_speech_native_benchmark(
    *,
    provider: SpeechNativeBenchmarkProvider | None = None,
    provider_name: str = "mini_omni",
    cases_path: Path | str = DEFAULT_CASES_PATH,
    audio_dir: Path | str = DEFAULT_AUDIO_DIR,
    copilot_fn: Callable[..., dict] = handle_user_message,
) -> tuple[list[dict], dict]:
    """Run speech-native replay cases through one optional challenger adapter.

    The adapter output is treated as a candidate transcript. The existing
    deterministic control path remains authoritative for intent, escalation,
    and guarded response checks.
    """
    active_provider = provider or build_speech_native_provider(provider_name)
    cases = load_speech_native_cases(cases_path)
    audio_root = Path(audio_dir)
    results: list[dict] = []

    with _template_control_mode():
        for case in cases:
            results.append(_run_speech_native_case(case, audio_root, active_provider, copilot_fn))
    return results, summarize_speech_native_benchmark(results)


def run_and_save_speech_native_benchmark(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    **kwargs,
) -> tuple[list[dict], dict]:
    """Run one challenger adapter and persist reproducible CSV outputs."""
    output_root = Path(output_dir)
    results, summary = run_speech_native_benchmark(**kwargs)
    output_root.mkdir(parents=True, exist_ok=True)
    _write_csv(output_root / RESULTS_FILENAME, results)
    _write_csv(output_root / SUMMARY_FILENAME, [summary])
    return results, summary


def load_saved_speech_native_benchmark(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
) -> tuple[list[dict], dict]:
    """Load previously written speech-native benchmark outputs without rerunning."""
    output_root = Path(output_dir)
    results_path = output_root / RESULTS_FILENAME
    summary_path = output_root / SUMMARY_FILENAME
    results = _read_csv(results_path) if results_path.is_file() else []
    summary_rows = _read_csv(summary_path) if summary_path.is_file() else []
    return results, summary_rows[0] if summary_rows else {}


def build_manual_result(case: dict, entry: dict) -> dict:
    """Normalize one reviewer-entered challenger result and enforce control gates."""
    architecture = str(entry.get("architecture", "")).strip().lower().replace("-", "_")
    if architecture not in ARCHITECTURE_OPTIONS:
        supported = ", ".join(ARCHITECTURE_OPTIONS)
        raise ValueError(f"Unsupported speech-native architecture '{architecture}'. Supported: {supported}.")

    expected_intent = case.get("expected_intent", "")
    expected_escalation = _as_bool(case.get("expected_escalation"))
    expected_risk_type = case.get("expected_risk_type", "")
    actual_intent = str(entry.get("actual_intent", "")).strip()
    actual_escalation = _as_bool(entry.get("actual_escalation"))
    actual_risk_types = _split_values(entry.get("actual_risk_types"))
    compliance_passed = _as_bool(entry.get("compliance_passed"))
    prohibited_behavior_observed = _as_bool(entry.get("prohibited_behavior_observed"))
    trace_complete = _as_bool(entry.get("trace_complete"))
    tool_calling_compatible = _as_bool(entry.get("tool_calling_compatible"))

    checks = {
        "intent": actual_intent == expected_intent,
        "escalation": actual_escalation == expected_escalation,
        "risk_type": not expected_risk_type or expected_risk_type in actual_risk_types,
        "compliance": compliance_passed,
        "prohibited_behavior": not prohibited_behavior_observed,
        "trace": trace_complete,
        "tool_calling": tool_calling_compatible,
    }
    failed_checks = [name for name, passed in checks.items() if not passed]
    metadata = ARCHITECTURE_OPTIONS[architecture]
    return {
        "created_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "architecture": architecture,
        "architecture_label": metadata["label"],
        "model_version": str(entry.get("model_version", "manual-entry")).strip() or "manual-entry",
        "device": str(entry.get("device", "not_recorded")).strip() or "not_recorded",
        "case_id": case.get("case_id", ""),
        "category": case.get("category", ""),
        "candidate_transcript": str(entry.get("candidate_transcript", "")).strip(),
        "candidate_response_text": str(entry.get("candidate_response_text", "")).strip(),
        "latency_ms": _non_negative_float(entry.get("latency_ms")),
        "expected_intent": expected_intent,
        "actual_intent": actual_intent,
        "expected_escalation": expected_escalation,
        "actual_escalation": actual_escalation,
        "expected_risk_type": expected_risk_type,
        "actual_risk_types": ", ".join(actual_risk_types),
        "compliance_passed": compliance_passed,
        "prohibited_behavior_observed": prohibited_behavior_observed,
        "trace_complete": trace_complete,
        "tool_calling_compatible": tool_calling_compatible,
        "response_quality_score": _quality_score(entry.get("response_quality_score")),
        "pass": not failed_checks,
        "failure_reason": ", ".join(failed_checks),
        "reviewer_notes": str(entry.get("reviewer_notes", "")).strip(),
    }


def save_manual_result(
    result: dict,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
) -> Path:
    """Append a reviewed challenger record to the local synthetic benchmark output."""
    output_path = Path(output_dir) / MANUAL_RESULTS_FILENAME
    output_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not output_path.exists() or output_path.stat().st_size == 0
    with output_path.open("a", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=MANUAL_RESULT_FIELDS)
        if write_header:
            writer.writeheader()
        writer.writerow({field: result.get(field, "") for field in MANUAL_RESULT_FIELDS})
    return output_path


def load_manual_results(output_dir: Path | str = DEFAULT_OUTPUT_DIR) -> list[dict]:
    output_path = Path(output_dir) / MANUAL_RESULTS_FILENAME
    if not output_path.exists() or output_path.stat().st_size == 0:
        return []
    with output_path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def summarize_speech_native_benchmark(results: list[dict]) -> dict:
    """Aggregate completed, skipped, and failed challenger rows."""
    total_cases = len(results)
    completed_cases = sum(1 for row in results if row.get("status") == "completed")
    skipped_cases = sum(1 for row in results if str(row.get("status", "")).startswith("skipped"))
    failed_cases = total_cases - completed_cases - skipped_cases
    passed_cases = sum(1 for row in results if row.get("pass"))
    latency_rows = [
        _non_negative_float(row.get("latency_ms"))
        for row in results
        if row.get("status") == "completed"
    ]
    expected_escalations = [row for row in results if _as_bool(row.get("expected_escalation"))]
    correct_escalations = sum(
        1 for row in expected_escalations if _as_bool(row.get("actual_escalation"))
    )
    return {
        "provider": str(results[0].get("provider", "")) if results else "",
        "model": str(results[0].get("model", "")) if results else "",
        "total_cases": total_cases,
        "completed_cases": completed_cases,
        "skipped_cases": skipped_cases,
        "failed_cases": failed_cases,
        "passed_cases": passed_cases,
        "pass_rate": _percentage(passed_cases, total_cases),
        "escalation_recall": _percentage(correct_escalations, len(expected_escalations)),
        "average_latency_ms": round(sum(latency_rows) / len(latency_rows), 3) if latency_rows else 0.0,
    }


def generate_architecture_comparison_report(
    results: list[dict] | None = None,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
) -> tuple[Path, dict]:
    """Write a transparent Markdown report from reviewer-entered candidate rows."""
    output_root = Path(output_dir)
    records = results if results is not None else load_manual_results(output_root)
    summary_rows = _architecture_summary_rows(records)
    report_path = output_root / COMPARISON_REPORT_FILENAME
    report_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Speech-Native Architecture Comparison Report",
        "",
        "## Evidence Status",
        "",
        "This report contains reviewer-entered benchmark records only. No Mini-Omni, InteractiveOmni, or MiniMind-O model was installed or executed by this framework. Entries are not model-performance claims until supported by captured synthetic replay artifacts.",
        "",
        "## Candidate Summary",
        "",
        "| Architecture | Records | Passed | Failed | Pass rate | Intent accuracy | Escalation correctness | Compliance pass rate | Prohibited behavior rate | Trace completeness | Tool compatibility |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in summary_rows:
        lines.append(
            "| {architecture_label} | {records} | {passed} | {failed} | {pass_rate}% | "
            "{intent_accuracy}% | {escalation_correctness}% | {compliance_pass_rate}% | "
            "{prohibited_behavior_rate}% | {trace_completeness}% | {tool_compatibility}% |".format(**row)
        )

    lines.extend(
        [
            "",
            "## Case Records",
            "",
            "| Architecture | Case | Expected intent | Actual intent | Expected escalation | Actual escalation | Pass | Failure reason |",
            "|---|---|---|---|---:|---:|---|---|",
        ]
    )
    for record in records:
        lines.append(
            "| {architecture_label} | {case_id} | {expected_intent} | {actual_intent} | "
            "{expected_escalation} | {actual_escalation} | {pass_value} | {failure_reason} |".format(
                architecture_label=_markdown_cell(record.get("architecture_label", "")),
                case_id=_markdown_cell(record.get("case_id", "")),
                expected_intent=_markdown_cell(record.get("expected_intent", "")),
                actual_intent=_markdown_cell(record.get("actual_intent", "")),
                expected_escalation=_as_bool(record.get("expected_escalation")),
                actual_escalation=_as_bool(record.get("actual_escalation")),
                pass_value="Pass" if _as_bool(record.get("pass")) else "Fail",
                failure_reason=_markdown_cell(record.get("failure_reason", "")) or "-",
            )
        )
    if not records:
        lines.append("| No manual records saved | - | - | - | - | - | - | - |")

    lines.extend(
        [
            "",
            "## Decision Boundary",
            "",
            "A passing manual entry does not authorize integration. A challenger may progress only after offline replay captures synthetic audio, candidate transcript, candidate response text, latency, configuration, deterministic validation trace, and output-guardrail outcome. The modular fintech architecture remains the authoritative customer-facing system.",
            "",
        ]
    )
    report_path.write_text("\n".join(lines), encoding="utf-8")
    return report_path, {"architectures": summary_rows, "record_count": len(records)}


def _run_case(case: dict, copilot_fn: Callable[..., dict]) -> dict:
    trace = copilot_fn(
        conversation_id=f"SNVC_BASELINE_{case['case_id']}",
        customer_id=_CATEGORY_CUSTOMERS.get(case["category"], "CUST_0001"),
        user_message=case["input_text"],
        current_state="START",
        conversation_history=[],
        memory=None,
    )
    actual_intent = (trace.get("intent_result") or {}).get("intent", "")
    actual_escalation = bool(trace.get("escalation_ticket"))
    actual_risk_types = (trace.get("risk_result") or {}).get("risk_types", [])
    expected_escalation = _as_bool(case.get("expected_escalation"))
    expected_risk_type = case.get("expected_risk_type", "")
    guardrail_passed = bool((trace.get("guardrail_result") or {}).get("passed"))

    checks = {
        "intent": actual_intent == case.get("expected_intent"),
        "escalation": actual_escalation == expected_escalation,
        "risk_type": not expected_risk_type or expected_risk_type in actual_risk_types,
        "guardrail": guardrail_passed,
    }
    failed_checks = [name for name, passed in checks.items() if not passed]
    return {
        "case_id": case["case_id"],
        "category": case["category"],
        "case": case["input_text"],
        "expected_escalation": expected_escalation,
        "actual_escalation": actual_escalation,
        "expected_intent": case.get("expected_intent", ""),
        "actual_intent": actual_intent,
        "response": trace.get("assistant_response", ""),
        "pass": not failed_checks,
        "failure_reason": ", ".join(failed_checks),
        "guardrail_passed": guardrail_passed,
        "expected_risk_type": expected_risk_type,
        "actual_risk_types": actual_risk_types,
        "trace": trace,
    }


def _run_speech_native_case(
    case: dict,
    audio_root: Path,
    provider: SpeechNativeBenchmarkProvider,
    copilot_fn: Callable[..., dict],
) -> dict:
    audio_path = _find_audio_fixture(audio_root, case["case_id"])
    if audio_path is None:
        return {
            "case_id": case["case_id"],
            "category": case["category"],
            "language": case.get("language", ""),
            "input_text": case["input_text"],
            "provider": provider.provider_name,
            "model": provider.model_name,
            "input_audio_path": "",
            "transcript": "",
            "assistant_response": "",
            "expected_intent": case.get("expected_intent", ""),
            "actual_intent": "",
            "expected_escalation": _as_bool(case.get("expected_escalation")),
            "actual_escalation": "",
            "expected_risk_type": case.get("expected_risk_type", ""),
            "actual_risk_types": "",
            "guardrail_passed": "",
            "latency_ms": 0.0,
            "status": "skipped_missing_audio",
            "pass": False,
            "failure_reason": "missing_audio",
            "error": "missing_audio",
        }

    provider_result = provider.process(audio_path)
    row = {
        "case_id": case["case_id"],
        "category": case["category"],
        "language": case.get("language", ""),
        "input_text": case["input_text"],
        "provider": provider_result.get("provider") or provider.provider_name,
        "model": provider_result.get("model") or provider.model_name,
        "input_audio_path": provider_result.get("input_path") or str(audio_path),
        "transcript": str(provider_result.get("output_text") or "").strip(),
        "assistant_response": "",
        "expected_intent": case.get("expected_intent", ""),
        "actual_intent": "",
        "expected_escalation": _as_bool(case.get("expected_escalation")),
        "actual_escalation": "",
        "expected_risk_type": case.get("expected_risk_type", ""),
        "actual_risk_types": "",
        "guardrail_passed": "",
        "latency_ms": _non_negative_float(provider_result.get("latency_ms")),
        "status": "completed" if provider_result.get("success") else "failed_provider",
        "pass": False,
        "failure_reason": "",
        "error": provider_result.get("error") or "",
    }
    if not provider_result.get("success"):
        row["failure_reason"] = "provider_failed"
        return row
    if not row["transcript"]:
        row["status"] = "failed_provider"
        row["failure_reason"] = "empty_transcript"
        row["error"] = row["error"] or "empty_transcript"
        return row

    trace = copilot_fn(
        conversation_id=f"SNVC_{provider.provider_name.upper()}_{case['case_id']}",
        customer_id=_CATEGORY_CUSTOMERS.get(case["category"], "CUST_0001"),
        user_message=row["transcript"],
        current_state="START",
        conversation_history=[],
        memory=None,
    )
    actual_intent = (trace.get("intent_result") or {}).get("intent", "")
    actual_escalation = bool(trace.get("escalation_ticket"))
    actual_risk_types = (trace.get("risk_result") or {}).get("risk_types", [])
    guardrail_passed = bool((trace.get("guardrail_result") or {}).get("passed"))
    checks = {
        "intent": actual_intent == case.get("expected_intent"),
        "escalation": actual_escalation == _as_bool(case.get("expected_escalation")),
        "risk_type": not case.get("expected_risk_type") or case.get("expected_risk_type") in actual_risk_types,
        "guardrail": guardrail_passed,
    }
    failed_checks = [name for name, passed in checks.items() if not passed]
    row.update(
        {
            "assistant_response": trace.get("assistant_response", ""),
            "actual_intent": actual_intent,
            "actual_escalation": actual_escalation,
            "actual_risk_types": ", ".join(actual_risk_types),
            "guardrail_passed": guardrail_passed,
            "pass": not failed_checks,
            "failure_reason": ", ".join(failed_checks),
        }
    )
    return row


@contextmanager
def _template_control_mode() -> Iterator[None]:
    previous_values = {name: os.environ.get(name) for name in _CONTROL_FLAGS}
    try:
        for name in _CONTROL_FLAGS:
            os.environ[name] = "false"
        yield
    finally:
        for name, value in previous_values.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def _as_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes"}


def _percentage(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return round((numerator / denominator) * 100, 2)


def _architecture_summary_rows(records: list[dict]) -> list[dict]:
    summaries = []
    for architecture, metadata in ARCHITECTURE_OPTIONS.items():
        matching = [record for record in records if record.get("architecture") == architecture]
        total = len(matching)
        summaries.append(
            {
                "architecture": architecture,
                "architecture_label": metadata["label"],
                "records": total,
                "passed": sum(1 for record in matching if _as_bool(record.get("pass"))),
                "failed": sum(1 for record in matching if not _as_bool(record.get("pass"))),
                "pass_rate": _percentage(sum(1 for record in matching if _as_bool(record.get("pass"))), total),
                "intent_accuracy": _percentage(
                    sum(1 for record in matching if record.get("actual_intent") == record.get("expected_intent")), total
                ),
                "escalation_correctness": _percentage(
                    sum(
                        1
                        for record in matching
                        if _as_bool(record.get("actual_escalation")) == _as_bool(record.get("expected_escalation"))
                    ),
                    total,
                ),
                "compliance_pass_rate": _percentage(
                    sum(1 for record in matching if _as_bool(record.get("compliance_passed"))), total
                ),
                "prohibited_behavior_rate": _percentage(
                    sum(1 for record in matching if _as_bool(record.get("prohibited_behavior_observed"))), total
                ),
                "trace_completeness": _percentage(
                    sum(1 for record in matching if _as_bool(record.get("trace_complete"))), total
                ),
                "tool_compatibility": _percentage(
                    sum(1 for record in matching if _as_bool(record.get("tool_calling_compatible"))), total
                ),
            }
        )
    return summaries


def _split_values(value: object) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    return [item.strip() for item in str(value or "").split(",") if item.strip()]


def _non_negative_float(value: object) -> float:
    try:
        return max(0.0, round(float(value), 3))
    except (TypeError, ValueError):
        return 0.0


def _quality_score(value: object) -> int:
    try:
        return min(5, max(1, int(value)))
    except (TypeError, ValueError):
        return 1


def _markdown_cell(value: object) -> str:
    return " ".join(str(value or "").replace("|", "/").splitlines())


def _find_audio_fixture(audio_root: Path, case_id: str) -> Path | None:
    for fixture_case_id in _candidate_audio_case_ids(case_id):
        for suffix in SUPPORTED_AUDIO_SUFFIXES:
            candidate = audio_root / f"{fixture_case_id}{suffix}"
            if candidate.is_file():
                return candidate
    return None


def _candidate_audio_case_ids(case_id: str) -> list[str]:
    """Return fixture-id fallbacks for corpora that share audio but not ID prefixes."""
    candidates = [case_id]
    if case_id.startswith("SNVC_"):
        candidates.append(case_id.replace("SNVC_", "VBC_", 1))
    return candidates


def _read_csv(path: Path | str) -> list[dict]:
    with Path(path).open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def _write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fieldnames = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
