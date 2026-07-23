"""OpenAI client wrapper for optional LLM response generation."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv


DEFAULT_LLM_MODEL = "gpt-4o-mini"
LLM_ENABLED_VALUES = {"1", "true", "yes", "on"}
PROJECT_ROOT = Path(__file__).resolve().parents[2]


class LLMClientError(RuntimeError):
    """Raised when the optional LLM client cannot produce a response."""


def is_llm_enabled(value: str | None = None) -> bool:
    raw_value = os.getenv("USE_LLM", "false") if value is None else value
    return str(raw_value).strip().lower() in LLM_ENABLED_VALUES


class OpenAILLMClient:
    """Thin OpenAI SDK wrapper that returns a JSON string."""

    def __init__(self, model: str | None = None, timeout: float = 20.0) -> None:
        load_dotenv(PROJECT_ROOT / ".env")
        self.model = model or os.getenv("OPENAI_MODEL") or DEFAULT_LLM_MODEL
        self.timeout = timeout
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise LLMClientError("The openai package is not installed.") from exc

        try:
            self._client = OpenAI(timeout=timeout)
        except Exception as exc:
            raise LLMClientError(f"Unable to initialize OpenAI client: {exc}") from exc

    def generate_json(self, system_prompt: str, user_prompt: str, response_schema: dict[str, Any]) -> str:
        try:
            completion = self._client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": "fintech_copilot_response",
                        "schema": response_schema,
                        "strict": True,
                    },
                },
                temperature=0.2,
            )
            content = completion.choices[0].message.content
        except Exception as exc:
            raise LLMClientError(f"OpenAI response generation failed: {exc}") from exc

        if not content:
            raise LLMClientError("OpenAI response generation returned empty content.")
        return content
