"""LiveKit access-token generation without requiring the LiveKit SDK at test time."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class LiveKitTokenConfigError(RuntimeError):
    """Raised when LiveKit token settings are missing."""


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


class LiveKitTokenService:
    def __init__(
        self,
        *,
        api_key: str | None = None,
        api_secret: str | None = None,
        url: str | None = None,
        ttl_seconds: int = 3600,
    ) -> None:
        load_dotenv(PROJECT_ROOT / ".env")
        self.api_key = api_key if api_key is not None else os.getenv("LIVEKIT_API_KEY", "")
        self.api_secret = api_secret if api_secret is not None else os.getenv("LIVEKIT_API_SECRET", "")
        self.url = url if url is not None else os.getenv("LIVEKIT_URL", "")
        self.ttl_seconds = int(ttl_seconds)

    def create_access_token(
        self,
        *,
        room_name: str,
        participant_identity: str,
        participant_name: str | None = None,
    ) -> dict:
        if not self.api_key or not self.api_secret or not self.url:
            raise LiveKitTokenConfigError("LIVEKIT_API_KEY, LIVEKIT_API_SECRET, and LIVEKIT_URL are required.")
        now = int(time.time())
        payload = {
            "iss": self.api_key,
            "sub": participant_identity,
            "nbf": now,
            "exp": now + self.ttl_seconds,
            "video": {
                "roomJoin": True,
                "room": room_name,
                "canPublish": True,
                "canSubscribe": True,
            },
        }
        if participant_name:
            payload["name"] = participant_name
        token = self._encode_jwt(payload)
        return {
            "token": token,
            "url": self.url,
            "room_name": room_name,
            "participant_identity": participant_identity,
            "expires_in_seconds": self.ttl_seconds,
        }

    def _encode_jwt(self, payload: dict) -> str:
        header = {"alg": "HS256", "typ": "JWT"}
        header_part = _b64url(json.dumps(header, separators=(",", ":"), sort_keys=True).encode("utf-8"))
        payload_part = _b64url(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
        signing_input = f"{header_part}.{payload_part}".encode("ascii")
        signature = hmac.new(self.api_secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
        return f"{header_part}.{payload_part}.{_b64url(signature)}"
