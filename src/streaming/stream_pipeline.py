"""Optional v1.6 streaming conversation pipeline."""

from __future__ import annotations

from pathlib import Path
from time import perf_counter
from typing import Any, Callable

from src.conversation.orchestrator import handle_user_message
from src.conversation.memory import commit_final_turn, get_context_for_orchestrator, memory_layers
from src.streaming.stream_metrics import (
    DEFAULT_STREAMING_LATENCY_LOG_PATH,
    append_streaming_latency_log,
)
from src.streaming.stream_session import StreamingConversationSession
from src.streaming.turn_detector import TurnDetector


PartialTranscriptFn = Callable[..., dict | str | None]
FinalTranscriptFn = Callable[..., dict | str | None]
CopilotFn = Callable[..., dict]
TTSFn = Callable[..., dict]


class StreamingConversationPipeline:
    """Half-duplex streaming wrapper around the existing governed copilot."""

    def __init__(
        self,
        *,
        partial_transcript_fn: PartialTranscriptFn | None = None,
        final_transcript_fn: FinalTranscriptFn | None = None,
        copilot_fn: CopilotFn = handle_user_message,
        tts_fn: TTSFn | None = None,
        turn_detector: TurnDetector | None = None,
        latency_log_path: Path | str | None = DEFAULT_STREAMING_LATENCY_LOG_PATH,
    ) -> None:
        self.partial_transcript_fn = partial_transcript_fn or _empty_transcript_event
        self.final_transcript_fn = final_transcript_fn
        self.copilot_fn = copilot_fn
        self.tts_fn = tts_fn
        self.turn_detector = turn_detector or TurnDetector()
        self.latency_log_path = latency_log_path
        self._rag_cache: dict[tuple, list[dict]] = {}
        self._tts_cache: dict[str, dict] = {}
        self._turn_result_cache: dict[tuple, dict] = {}

    def receive_audio_chunk(
        self,
        session: StreamingConversationSession,
        audio_bytes: bytes,
        *,
        mime_type: str = "audio/wav",
        duration_ms: int = 0,
        partial_text: str | None = None,
        confidence: float | None = None,
    ) -> dict:
        chunk = session.receive_audio_chunk(
            audio_bytes,
            mime_type=mime_type,
            duration_ms=duration_ms,
        )
        transcript_payload = _normalize_transcript_payload(
            partial_text
            if partial_text is not None
            else self.partial_transcript_fn(chunk=chunk, session=session)
        )
        partial_event = None
        if transcript_payload["text"]:
            partial_event = session.update_partial_transcript(
                transcript_payload["text"],
                confidence=confidence if confidence is not None else transcript_payload.get("confidence"),
            )
        return {
            "success": True,
            "status": "partial_transcript" if partial_event else "audio_received",
            "session_id": session.session_id,
            "chunk": chunk.snapshot(),
            "partial_event": partial_event,
            "partial_transcript": (partial_event or {}).get("text", session.transcript.current_text()),
            "copilot_called": False,
            "latency": session.metrics.snapshot(),
            "latency_result": session.metrics.structured_result(
                conversation_id=session.conversation_id,
                turn_id=session.turn_id,
                success=True,
            ),
            "session": session.snapshot(),
        }

    def request_manual_stop(self, session: StreamingConversationSession) -> dict:
        session.request_manual_stop()
        detection = self.turn_detector.evaluate(
            chunk_count=session.chunk_count(),
            has_partial_transcript=session.transcript.has_partial(),
            manual_stop=True,
        )
        return {
            "success": True,
            "status": "turn_end_detected",
            "turn_detection": detection.snapshot(),
            "session": session.snapshot(),
        }

    def finalize_turn(
        self,
        session: StreamingConversationSession,
        *,
        final_text: str | None = None,
        confidence: float | None = None,
        manual_stop: bool = False,
        silence_ms: int | None = None,
        llm_client: Any | None = None,
        rag_query_fn: Callable[..., list[dict]] | None = None,
    ) -> dict:
        detection = self.turn_detector.evaluate(
            chunk_count=session.chunk_count(),
            has_partial_transcript=session.transcript.has_partial(),
            manual_stop=manual_stop or session.manual_stop_requested,
            silence_ms=silence_ms,
        )
        if not detection.should_finalize:
            return {
                "success": False,
                "status": "waiting",
                "error_code": "STREAM_TURN_NOT_FINALIZED",
                "turn_detection": detection.snapshot(),
                "copilot_called": False,
                "latency": session.metrics.snapshot(),
                "latency_result": session.metrics.structured_result(
                    conversation_id=session.conversation_id,
                    turn_id=session.turn_id,
                    success=False,
                ),
                "session": session.snapshot(),
            }

        final_payload = _normalize_transcript_payload(
            final_text
            if final_text is not None
            else self._resolve_final_transcript(session)
        )
        resolved_final_text = final_payload["text"].strip()
        final_event = session.confirm_final_transcript(
            resolved_final_text,
            confidence=confidence if confidence is not None else final_payload.get("confidence"),
        )
        if not resolved_final_text:
            latency = session.metrics.finish()
            latency_result = session.metrics.structured_result(
                conversation_id=session.conversation_id,
                turn_id=session.turn_id,
                success=False,
            )
            result = {
                "success": False,
                "status": "failed",
                "error_code": "EMPTY_FINAL_TRANSCRIPT",
                "final_transcript_event": final_event,
                "turn_detection": detection.snapshot(),
                "copilot_called": False,
                "latency": latency,
                "latency_result": latency_result,
                "session": session.snapshot(),
            }
            self._record_latency_result(latency_result)
            session.apply_result(result)
            return result

        cache_key = (
            session.conversation_id,
            session.turn_id,
            resolved_final_text,
        )
        if cache_key in self._turn_result_cache:
            cached_result = dict(self._turn_result_cache[cache_key])
            session.apply_result(cached_result)
            return cached_result

        session.metrics.mark_agent_start()
        agent_started_at = perf_counter()
        committed_memory_context = get_context_for_orchestrator(
            session.memory,
            session.conversation_id,
            session.customer_id,
            session.current_state,
        )
        with session.metrics.measure("agent_response_ms"):
            trace = self.copilot_fn(
                conversation_id=session.conversation_id,
                customer_id=session.customer_id,
                user_message=resolved_final_text,
                current_state=session.current_state,
                conversation_history=list(session.conversation_history),
                memory=committed_memory_context,
                llm_client=llm_client,
                rag_query_fn=self._cached_rag_query_fn(rag_query_fn) if rag_query_fn else None,
            )
        agent_elapsed_ms = (perf_counter() - agent_started_at) * 1000
        session.metrics.apply_copilot_trace_timings(trace, fallback_agent_ms=agent_elapsed_ms)

        tts_result = {}
        if self.tts_fn:
            assistant_response = str(trace.get("assistant_response") or "")
            if assistant_response in self._tts_cache:
                tts_result = dict(self._tts_cache[assistant_response])
            else:
                with session.metrics.measure("tts_generation_ms"):
                    tts_result = self.tts_fn(assistant_response)
                self._tts_cache[assistant_response] = {
                    key: value for key, value in tts_result.items() if key != "audio_bytes"
                }
            if tts_result.get("success"):
                session.metrics.mark_first_audio_response()

        session.apply_copilot_trace(trace, final_transcript=resolved_final_text)
        session.memory = commit_final_turn(
            committed_memory_context,
            final_transcript=resolved_final_text,
            previous_state=str(trace.get("previous_state") or session.current_state),
            current_state=str(trace.get("current_state") or session.current_state),
            intent_result=trace.get("intent_result")
            or {"intent": (trace.get("memory") or {}).get("last_final_intent") or (trace.get("memory") or {}).get("last_intent") or "unknown"},
            use_case=(trace.get("memory") or {}).get("use_case", committed_memory_context.get("use_case", "mixed")),
            tool_results=trace.get("tool_results") or {},
            risk_result=trace.get("risk_result") or {},
            retrieved_policies=trace.get("retrieved_policies") or {},
            turn_id=session.turn_id,
        )
        trace = {
            **trace,
            "memory": session.memory,
            "memory_layers": memory_layers(
                session.memory,
                session.conversation_id,
                session.customer_id,
                session.current_state,
            ),
        }
        latency = session.metrics.finish()
        latency_result = session.metrics.structured_result(
            conversation_id=session.conversation_id,
            turn_id=session.turn_id,
            success=True,
        )
        result = {
            "success": True,
            "status": "completed",
            "session_id": session.session_id,
            "conversation_id": session.conversation_id,
            "customer_id": session.customer_id,
            "transcript": resolved_final_text,
            "assistant_response": trace.get("assistant_response", ""),
            "previous_state": trace.get("previous_state", ""),
            "current_state": trace.get("current_state", session.current_state),
            "final_transcript_event": final_event,
            "partial_transcripts": session.transcript.snapshot()["events"],
            "turn_detection": detection.snapshot(),
            "copilot_called": True,
            "latency": latency,
            "latency_result": latency_result,
            "trace": trace,
            "tts_result": {key: value for key, value in tts_result.items() if key != "audio_bytes"},
            "memory": session.memory,
            "session": session.snapshot(),
        }
        self._record_latency_result(latency_result)
        session.apply_result(result)
        self._turn_result_cache[cache_key] = dict(result)
        return result

    def _resolve_final_transcript(self, session: StreamingConversationSession) -> dict | str | None:
        if self.final_transcript_fn:
            return self.final_transcript_fn(session=session)
        return session.transcript.current_text()

    def _cached_rag_query_fn(self, query_fn: Callable[..., list[dict]]) -> Callable[..., list[dict]]:
        def cached_query_fn(**kwargs: Any) -> list[dict]:
            cache_key = tuple(sorted((key, _cacheable_value(value)) for key, value in kwargs.items()))
            if cache_key not in self._rag_cache:
                self._rag_cache[cache_key] = query_fn(**kwargs)
            return list(self._rag_cache[cache_key])

        return cached_query_fn

    def _record_latency_result(self, latency_result: dict) -> None:
        if self.latency_log_path is None:
            return
        append_streaming_latency_log(latency_result, self.latency_log_path)


def _empty_transcript_event(**_: Any) -> dict:
    return {"text": "", "confidence": None}


def _normalize_transcript_payload(payload: dict | str | None) -> dict:
    if isinstance(payload, dict):
        return {
            "text": str(payload.get("text") or payload.get("transcript") or "").strip(),
            "confidence": payload.get("confidence"),
        }
    return {
        "text": str(payload or "").strip(),
        "confidence": None,
    }


def _cacheable_value(value: Any) -> Any:
    if isinstance(value, (str, int, float, bool, type(None))):
        return value
    if isinstance(value, Path):
        return str(value)
    return repr(value)
