"""Synthetic demo session store for LiveKit voice-room experiments."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from src.conversation import states
from src.data.data_loader import load_conversation_scenarios, load_customers
from src.livekit_backend.contracts import DemoOptionsResponse, DemoSessionResponse, PUBLIC_DEMO_DISCLAIMERS
from src.livekit_backend.public_demo import PublicDemoConfig


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass
class DemoSession:
    session_id: str
    room_name: str
    customer_id: str
    scenario_id: str | None
    scenario_name: str | None
    opening_user_message: str | None
    current_state: str
    participant_label: str
    conversation_history: list[dict] = field(default_factory=list)
    memory: dict | None = None
    created_at: str = field(default_factory=_utc_now)
    updated_at: str = field(default_factory=_utc_now)
    expires_at: str = field(default_factory=_utc_now)

    def snapshot(self) -> dict:
        return {
            "session_id": self.session_id,
            "room_name": self.room_name,
            "customer_id": self.customer_id,
            "scenario_id": self.scenario_id,
            "scenario_name": self.scenario_name,
            "opening_user_message": self.opening_user_message,
            "current_state": self.current_state,
            "participant_label": self.participant_label,
            "conversation_history": list(self.conversation_history),
            "memory": self.memory,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "expires_at": self.expires_at,
        }

    def to_response(self) -> DemoSessionResponse:
        return DemoSessionResponse(
            session_id=self.session_id,
            room_name=self.room_name,
            customer_id=self.customer_id,
            scenario_id=self.scenario_id,
            scenario_name=self.scenario_name,
            opening_user_message=self.opening_user_message,
            initial_state=self.current_state,
            participant_label=self.participant_label,
            disclaimers=list(PUBLIC_DEMO_DISCLAIMERS),
        )


class DemoSessionStore:
    def __init__(self, *, session_ttl_seconds: int | None = None) -> None:
        self._sessions: dict[str, DemoSession] = {}
        ttl_from_env = PublicDemoConfig.from_env().session_ttl_seconds
        self.session_ttl_seconds = int(session_ttl_seconds if session_ttl_seconds is not None else ttl_from_env)

    def demo_options(self) -> DemoOptionsResponse:
        customers = load_customers()
        scenarios = load_conversation_scenarios()
        customer_rows = [
            {
                "customer_id": str(row.customer_id),
                "preferred_language": str(row.preferred_language),
                "customer_segment": str(row.customer_segment),
            }
            for row in customers.itertuples()
        ]
        scenario_rows = [
            {
                "scenario_id": str(row.scenario_id),
                "scenario_name": str(row.scenario_name),
                "customer_id": str(row.customer_id),
                "use_case": str(row.use_case),
                "opening_user_message": str(row.opening_user_message),
                "expected_start_state": str(row.expected_start_state),
            }
            for row in scenarios.itertuples()
        ]
        return DemoOptionsResponse(customers=customer_rows, scenarios=scenario_rows)

    def create_session(
        self,
        *,
        customer_id: str | None = None,
        scenario_id: str | None = None,
        participant_label: str | None = None,
    ) -> DemoSession:
        customers = load_customers()
        scenarios = load_conversation_scenarios()

        scenario = None
        if scenario_id:
            scenario_rows = scenarios[scenarios["scenario_id"] == scenario_id]
            if scenario_rows.empty:
                raise ValueError(f"Unknown synthetic scenario_id: {scenario_id}")
            scenario = scenario_rows.iloc[0]
            customer_id = str(scenario["customer_id"])
        elif not customer_id:
            scenario = scenarios.iloc[0]
            scenario_id = str(scenario["scenario_id"])
            customer_id = str(scenario["customer_id"])

        customer_rows = customers[customers["customer_id"] == str(customer_id)]
        if customer_rows.empty:
            raise ValueError(f"Unknown synthetic customer_id: {customer_id}")

        session_id = f"LKS_{uuid4().hex[:8].upper()}"
        room_name = f"demo-{session_id.lower()}"
        initial_state = str(scenario["expected_start_state"]) if scenario is not None else states.START
        session = DemoSession(
            session_id=session_id,
            room_name=room_name,
            customer_id=str(customer_id),
            scenario_id=str(scenario_id) if scenario_id else None,
            scenario_name=str(scenario["scenario_name"]) if scenario is not None else None,
            opening_user_message=str(scenario["opening_user_message"]) if scenario is not None else None,
            current_state=initial_state or states.START,
            participant_label=participant_label or "demo_participant",
            expires_at=_expires_at(self.session_ttl_seconds),
        )
        self._sessions[session_id] = session
        return session

    def get_session(self, session_id: str) -> DemoSession:
        try:
            session = self._sessions[session_id]
        except KeyError as exc:
            raise ValueError(f"Unknown demo session_id: {session_id}") from exc
        if _is_expired(session.expires_at):
            self._sessions.pop(session_id, None)
            raise ValueError(f"Demo session expired: {session_id}")
        now = _utc_now()
        session.updated_at = now
        session.expires_at = _expires_at(self.session_ttl_seconds)
        return session


def _expires_at(ttl_seconds: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(seconds=max(1, int(ttl_seconds)))).replace(microsecond=0).isoformat()


def _is_expired(timestamp: str) -> bool:
    return datetime.fromisoformat(timestamp) <= datetime.now(timezone.utc)
