"""Provider-neutral result contract for voice benchmark adapters."""

from __future__ import annotations

from pathlib import Path


RESULT_FIELDS = {
    "success",
    "provider",
    "model",
    "input_path",
    "output_text",
    "output_audio_path",
    "latency_ms",
    "error",
}


def provider_result(
    *,
    success: bool,
    provider: str,
    model: str,
    input_path: Path | str | None = None,
    output_text: str = "",
    output_audio_path: Path | str | None = None,
    latency_ms: float = 0.0,
    error: str | None = None,
) -> dict:
    """Build the stable structured result returned by every benchmark provider."""
    return {
        "success": success,
        "provider": provider,
        "model": model,
        "input_path": str(input_path) if input_path is not None else None,
        "output_text": output_text,
        "output_audio_path": str(output_audio_path) if output_audio_path is not None else None,
        "latency_ms": round(latency_ms, 3),
        "error": error,
    }
