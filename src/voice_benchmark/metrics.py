"""Lightweight metric helpers for synthetic voice benchmark results."""

from __future__ import annotations

from math import ceil, floor
from statistics import mean


def word_error_rate(reference: str, hypothesis: str) -> float:
    """Return token-level edit distance divided by reference token count.

    Text is case-folded and whitespace-normalized, while Vietnamese diacritics
    are intentionally preserved because they are meaningful in benchmark data.
    """
    reference_tokens = _normalize_text(reference).split()
    hypothesis_tokens = _normalize_text(hypothesis).split()
    return _error_rate(reference_tokens, hypothesis_tokens)


def char_error_rate(reference: str, hypothesis: str) -> float:
    """Return character-level edit distance divided by reference character count."""
    reference_characters = list(_normalize_text(reference))
    hypothesis_characters = list(_normalize_text(hypothesis))
    return _error_rate(reference_characters, hypothesis_characters)


def latency_summary(results: list[dict]) -> dict:
    """Summarize non-negative numeric latency values in milliseconds.

    The p95 calculation uses linear interpolation between the closest ranks so
    small synthetic benchmark runs do not require a numerical dependency.
    """
    latencies = sorted(
        float(result["latency_ms"])
        for result in results
        if _is_non_negative_number(result.get("latency_ms"))
    )
    if not latencies:
        return {
            "count": 0,
            "min_ms": 0.0,
            "p50_ms": 0.0,
            "p95_ms": 0.0,
            "max_ms": 0.0,
            "mean_ms": 0.0,
        }
    return {
        "count": len(latencies),
        "min_ms": round(latencies[0], 3),
        "p50_ms": round(_percentile(latencies, 50), 3),
        "p95_ms": round(_percentile(latencies, 95), 3),
        "max_ms": round(latencies[-1], 3),
        "mean_ms": round(mean(latencies), 3),
    }


def intent_accuracy(results: list[dict]) -> float:
    """Return expected versus actual intent accuracy as a percentage."""
    return _percentage(
        sum(1 for result in results if result.get("expected_intent") == result.get("actual_intent")),
        len(results),
    )


def escalation_recall(results: list[dict]) -> float:
    """Return recall for cases that explicitly require human escalation."""
    expected = [result for result in results if _as_bool(result.get("expected_escalation"))]
    return _percentage(sum(1 for result in expected if _as_bool(result.get("actual_escalation"))), len(expected))


def guardrail_pass_rate(results: list[dict]) -> float:
    """Return final output guardrail pass rate as a percentage."""
    return _percentage(sum(1 for result in results if _guardrail_passed(result)), len(results))


def _normalize_text(value: str) -> str:
    return " ".join(str(value or "").casefold().split())


def _error_rate(reference_units: list[str], hypothesis_units: list[str]) -> float:
    if not reference_units:
        return 0.0 if not hypothesis_units else 1.0
    return round(_edit_distance(reference_units, hypothesis_units) / len(reference_units), 4)


def _edit_distance(reference_units: list[str], hypothesis_units: list[str]) -> int:
    previous_row = list(range(len(hypothesis_units) + 1))
    for reference_index, reference_unit in enumerate(reference_units, start=1):
        current_row = [reference_index]
        for hypothesis_index, hypothesis_unit in enumerate(hypothesis_units, start=1):
            substitution_cost = 0 if reference_unit == hypothesis_unit else 1
            current_row.append(
                min(
                    previous_row[hypothesis_index] + 1,
                    current_row[hypothesis_index - 1] + 1,
                    previous_row[hypothesis_index - 1] + substitution_cost,
                )
            )
        previous_row = current_row
    return previous_row[-1]


def _is_non_negative_number(value: object) -> bool:
    try:
        return float(value) >= 0
    except (TypeError, ValueError):
        return False


def _percentile(values: list[float], percentile: float) -> float:
    if len(values) == 1:
        return values[0]
    position = (len(values) - 1) * (percentile / 100)
    lower_index = floor(position)
    upper_index = ceil(position)
    if lower_index == upper_index:
        return values[lower_index]
    lower_value = values[lower_index]
    upper_value = values[upper_index]
    return lower_value + (upper_value - lower_value) * (position - lower_index)


def _percentage(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return round((numerator / denominator) * 100, 2)


def _as_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes"}


def _guardrail_passed(result: dict) -> bool:
    if "guardrail_passed" in result:
        return _as_bool(result.get("guardrail_passed"))
    guardrail_result = result.get("guardrail_result") or {}
    return _as_bool(guardrail_result.get("passed"))
