"""Public-demo safety controls for the LiveKit synthetic frontend/backend path."""

from __future__ import annotations

import json
import os
import re
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_AUDIT_LOG_PATH = Path("data/outputs/livekit_public_demo_audit.jsonl")
DEMO_PASSWORD_HEADER = "x-demo-password"

_PHONE_PATTERN = re.compile(r"(?<!\d)(?:\+?84|0)\d{8,10}(?!\d)")
_LONG_DIGIT_PATTERN = re.compile(r"(?<!\d)\d{9,16}(?!\d)")
_SENSITIVE_IDENTIFIER_PATTERN = re.compile(
    r"\b(account number|card number|loan number|national id|passport|social security|ssn|cmnd|cccd|"
    r"s[oố]\s*t[aà]i\s*kho[aả]n|c[aă]n\s*c[uướ]c|ch[uứ]ng\s*minh)\b",
    re.IGNORECASE,
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class PublicDemoSafetyError(ValueError):
    def __init__(self, detail: str, status_code: int = 400) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


@dataclass
class PublicDemoConfig:
    demo_password: str = ""
    rate_limit_requests: int = 40
    rate_limit_window_seconds: int = 60
    session_ttl_seconds: int = 1800

    @classmethod
    def from_env(cls) -> "PublicDemoConfig":
        load_dotenv(PROJECT_ROOT / ".env")
        return cls(
            demo_password=os.getenv("DEMO_PASSWORD", "").strip(),
            rate_limit_requests=int(os.getenv("DEMO_RATE_LIMIT_REQUESTS", "40")),
            rate_limit_window_seconds=int(os.getenv("DEMO_RATE_LIMIT_WINDOW_SECONDS", "60")),
            session_ttl_seconds=int(os.getenv("DEMO_SESSION_TTL_SECONDS", "1800")),
        )


class PublicDemoAuditLogger:
    """Write minimal synthetic-only audit records."""

    def __init__(self, log_path: Path | str = DEFAULT_AUDIT_LOG_PATH) -> None:
        self.log_path = Path(log_path)

    def log(self, record: dict[str, Any]) -> None:
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")


class InMemoryRateLimiter:
    def __init__(self, *, max_requests: int, window_seconds: int) -> None:
        self.max_requests = max(1, int(max_requests))
        self.window_seconds = max(1, int(window_seconds))
        self._events: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, *, now: float) -> None:
        events = self._events[key]
        cutoff = now - self.window_seconds
        while events and events[0] <= cutoff:
            events.popleft()
        if len(events) >= self.max_requests:
            raise PublicDemoSafetyError(
                "Demo rate limit exceeded. Please wait a moment and try again.",
                status_code=429,
            )
        events.append(now)


class PublicDemoSafetyController:
    def __init__(
        self,
        config: PublicDemoConfig | None = None,
        audit_logger: PublicDemoAuditLogger | None = None,
        rate_limiter: InMemoryRateLimiter | None = None,
    ) -> None:
        self.config = config or PublicDemoConfig.from_env()
        self.audit_logger = audit_logger or PublicDemoAuditLogger()
        self.rate_limiter = rate_limiter or InMemoryRateLimiter(
            max_requests=self.config.rate_limit_requests,
            window_seconds=self.config.rate_limit_window_seconds,
        )

    def require_demo_password(self, request: Any) -> None:
        if not self.config.demo_password:
            return
        supplied = str(request.headers.get(DEMO_PASSWORD_HEADER, "")).strip()
        if supplied != self.config.demo_password:
            raise PublicDemoSafetyError("Demo password required.", status_code=401)

    def reject_uploads(self, request: Any) -> None:
        content_type = str(request.headers.get("content-type", "")).lower()
        if content_type.startswith("multipart/form-data") or "application/octet-stream" in content_type:
            raise PublicDemoSafetyError("File uploads are disabled for the synthetic public demo.", status_code=415)

    def enforce_rate_limit(self, request: Any) -> None:
        client_host = getattr(getattr(request, "client", None), "host", "unknown")
        path = getattr(getattr(request, "url", None), "path", "/")
        method = getattr(request, "method", "GET")
        key = f"{client_host}:{method}:{path}"
        now = datetime.now(timezone.utc).timestamp()
        self.rate_limiter.check(key, now=now)

    def validate_user_message(self, user_message: str) -> None:
        cleaned = str(user_message or "").strip()
        if not cleaned:
            raise PublicDemoSafetyError("A user message is required.", status_code=400)
        if _PHONE_PATTERN.search(cleaned):
            raise PublicDemoSafetyError(
                "Phone numbers are not accepted in the public synthetic demo.",
                status_code=400,
            )
        if _SENSITIVE_IDENTIFIER_PATTERN.search(cleaned) or _LONG_DIGIT_PATTERN.search(cleaned):
            raise PublicDemoSafetyError(
                "Account identifiers and national ID details are not accepted in the public synthetic demo.",
                status_code=400,
            )

    def audit_event(
        self,
        *,
        event_type: str,
        session: Any | None = None,
        request: Any | None = None,
        success: bool = True,
        detail: str | None = None,
        trace: dict[str, Any] | None = None,
    ) -> None:
        record = {
            "event_type": event_type,
            "timestamp": _utc_now(),
            "success": success,
            "detail": detail,
            "client_host": getattr(getattr(request, "client", None), "host", None),
            "customer_id": getattr(session, "customer_id", None),
            "scenario_id": getattr(session, "scenario_id", None),
            "session_id": getattr(session, "session_id", None),
            "trace": self._sanitize_trace(trace or {}),
        }
        self.audit_logger.log(record)

    def _sanitize_trace(self, trace: dict[str, Any]) -> dict[str, Any]:
        if not trace:
            return {}
        risk_result = trace.get("risk_result") or {}
        return {
            "previous_state": trace.get("previous_state"),
            "current_state": trace.get("current_state"),
            "tool_calls": list(trace.get("tool_calls") or []),
            "selected_agent": trace.get("selected_agent"),
            "guardrail_passed": bool((trace.get("guardrail_result") or {}).get("passed", False)),
            "escalated": bool(trace.get("escalation_ticket")),
            "risk_level": risk_result.get("risk_level"),
            "risk_types": list(risk_result.get("risk_types") or []),
        }

