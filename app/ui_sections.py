"""Streamlit UI sections for the fintech copilot MVP."""

from __future__ import annotations

import csv
import importlib
import json
import os
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from src.conversation import states
from src.conversation import intent_classifier
from src.conversation import memory as conversation_memory
from src.conversation import orchestrator
from src.conversation import response_generator
from src.conversation import state_machine
from src.data import data_loader
from src.data.data_loader import (
    load_all_data,
    load_collection_cases,
    load_conversation_scenarios,
    load_customers,
    load_loans,
    load_offers,
    load_payments,
)
from src.evaluation import eval_metrics
from src.evaluation import eval_runner
from src.evaluation import llm_rag_eval_runner
from src.evaluation import agent_eval_runner
from src.evaluation import realtime_voice_eval
from src.evaluation import streaming_conversation_eval
from src.evaluation import streaming_stt_eval
from src.evaluation import voice_eval_runner
from src.evaluation.eval_metrics import compute_eval_metrics
from src.barge_in.barge_in_orchestrator import (
    create_barge_in_session,
    detect_and_handle_interruption,
    mark_user_final_transcript,
    mark_user_partial_transcript,
    start_assistant_playback,
)
from src.barge_in.barge_in_session import BargeInSession
from src.streaming_voice.stream_session import StreamingVoiceSession
from src.streaming_voice.streaming_stt import SimulatedStreamingSTTClient
from src.tools.customer_tools import get_customer_profile
from src.realtime_voice.session import RealtimeVoiceSession
from src.voice.audio_io import save_audio_bytes
from src.voice import formatting as voice_formatting
from src.voice import tts as voice_tts
from src.voice import voice_orchestrator
from src.voice_benchmark import openai_baseline_runner
from src.voice_benchmark import factory as voice_benchmark_factory
from src.voice_benchmark import speech_native_benchmark_runner
from src.voice_benchmark import stt_providers as benchmark_stt_providers
from src.voice_benchmark import tts_providers as benchmark_tts_providers


OUTPUT_DIR = Path("data/outputs")

CONVERSATION_LOG_FIELDS = [
    "created_at",
    "conversation_id",
    "customer_id",
    "user_message",
    "assistant_response",
    "previous_state",
    "current_state",
    "intent",
    "risk_level",
    "escalated",
    "tool_calls",
]

CALL_SUMMARY_FIELDS = [
    "conversation_id",
    "customer_id",
    "summary",
    "use_case",
    "customer_intent",
    "key_points",
    "outcome",
    "risk_flags",
    "next_action",
    "requires_human_review",
    "tool_output_count",
]

HUMAN_REVIEW_FIELDS = [
    "ticket_id",
    "conversation_id",
    "customer_id",
    "ticket_status",
    "human_team",
    "risk_level",
    "risk_types",
    "escalation_reason",
    "conversation_summary",
    "latest_user_message",
    "current_state",
    "created_at",
    "recommended_next_action",
]

TTS_MANUAL_REVIEW_FIELDS = [
    "created_at",
    "provider",
    "model",
    "phrase_id",
    "input_text",
    "output_audio_path",
    "latency_ms",
    "naturalness_score",
    "vietnamese_pronunciation_score",
    "fintech_term_clarity_score",
    "tone_appropriateness_score",
    "audio_stability_score",
    "review_notes",
]

TTS_MANUAL_REVIEW_CASES = {
    "loan_information": "Tôi có thể hỗ trợ kiểm tra thông tin khoản vay trong dữ liệu mô phỏng.",
    "overdue_status": "Theo dữ liệu mô phỏng, tài khoản hiện có một khoản thanh toán đang quá hạn.",
    "hardship_escalation": "Tôi rất tiếc khi nghe về tình huống của anh/chị. Trường hợp này nên được chuyển cho nhân viên hỗ trợ xem xét.",
    "legal_escalation": "Tôi không thể cung cấp tư vấn pháp lý. Tôi sẽ chuyển thông tin này cho bộ phận phù hợp.",
}

FOUR_TURN_DEMO_SCRIPTS = {
    "SCN_0001": [
        "Do I have any loan offer available?",
        "What are the terms and monthly payment?",
        "Can you explain the offer?",
        "Sounds good. What is the next step?",
    ],
    "SCN_0002": [
        "I missed my payment. What should I do?",
        "How much do I owe?",
        "Can I pay later or make a partial payment?",
        "I can pay tomorrow.",
    ],
    "SCN_0008": [
        "How much is overdue?",
        "What happens if I cannot pay the full amount today?",
        "Can I pay later or make a partial payment?",
        "I can pay tomorrow.",
    ],
    "SCN_0010": [
        "Did I miss a payment?",
        "How much do I owe?",
        "Can I pay later or make a partial payment?",
        "I can pay tomorrow.",
    ],
    "SCN_0012": [
        "What can I do about this overdue balance?",
        "How much do I owe?",
        "Can I pay later or make a partial payment?",
        "I can pay tomorrow.",
    ],
}

RUNTIME_TEST_MODES = {
    "v0.5_agent_only": {
        "label": "v0.5 Agent-only control",
        "description": "Agents on, RAG off, LLM off. Best first check for routing, plans, blocked actions, and compliance.",
        "flags": {"USE_AGENTS": "true", "USE_RAG": "false", "USE_LLM": "false"},
    },
    "v0.5_full": {
        "label": "v0.5 Full agents + RAG + LLM",
        "description": "Agents, local policy RAG, and LLM on. Best portfolio demo mode after agent-only passes.",
        "flags": {"USE_AGENTS": "true", "USE_RAG": "true", "USE_LLM": "true"},
    },
    "v0.3_baseline": {
        "label": "v0.3 RAG + LLM baseline",
        "description": "Agents off, RAG and LLM on. Use this to compare against full v0.5.",
        "flags": {"USE_AGENTS": "false", "USE_RAG": "true", "USE_LLM": "true"},
    },
}


def _ensure_session_state() -> None:
    st.session_state.setdefault("conversation_id", f"CONV_{uuid4().hex[:8].upper()}")
    st.session_state.setdefault("current_state", states.START)
    st.session_state.setdefault("messages", [])
    st.session_state.setdefault("conversation_memory", None)
    st.session_state.setdefault("latest_trace", None)
    st.session_state.setdefault("human_review_cases", [])
    st.session_state.setdefault("evaluation_results", None)
    st.session_state.setdefault("evaluation_metrics", None)
    st.session_state.setdefault("multiturn_evaluation_results", None)
    st.session_state.setdefault("multiturn_evaluation_metrics", None)
    st.session_state.setdefault("llm_rag_evaluation_results", None)
    st.session_state.setdefault("llm_rag_evaluation_metrics", None)
    st.session_state.setdefault("agent_evaluation_results", None)
    st.session_state.setdefault("agent_evaluation_metrics", None)
    st.session_state.setdefault("voice_evaluation_results", None)
    st.session_state.setdefault("voice_evaluation_metrics", None)
    st.session_state.setdefault("realtime_voice_evaluation_results", None)
    st.session_state.setdefault("realtime_voice_evaluation_metrics", None)
    st.session_state.setdefault("streaming_stt_evaluation_results", None)
    st.session_state.setdefault("streaming_stt_evaluation_metrics", None)
    st.session_state.setdefault("streaming_conversation_evaluation_results", None)
    st.session_state.setdefault("streaming_conversation_evaluation_metrics", None)
    st.session_state.setdefault("voice_benchmark_results", None)
    st.session_state.setdefault("voice_benchmark_summary", None)
    st.session_state.setdefault("voice_tts_benchmark_results", None)
    st.session_state.setdefault("voice_tts_benchmark_summary", None)
    st.session_state.setdefault("voice_tts_manual_result", None)
    st.session_state.setdefault("voice_tts_manual_provider", None)
    st.session_state.setdefault("voice_tts_manual_provider_key", None)
    st.session_state.setdefault("realtime_voice_session", None)
    st.session_state.setdefault("realtime_voice_session_key", None)
    st.session_state.setdefault("latest_realtime_voice_result", None)
    st.session_state.setdefault("latest_realtime_saved_audio_path", None)
    st.session_state.setdefault("streaming_voice_session", None)
    st.session_state.setdefault("streaming_voice_session_key", None)
    st.session_state.setdefault("streaming_stt_client", None)
    st.session_state.setdefault("latest_streaming_voice_result", None)
    st.session_state.setdefault("streaming_chunk_plan", [])
    st.session_state.setdefault("barge_in_session", None)
    st.session_state.setdefault("barge_in_session_key", None)
    st.session_state.setdefault("barge_in_stt_client", None)
    st.session_state.setdefault("barge_in_chunk_plan", [])
    st.session_state.setdefault("latest_barge_in_result", None)
    st.session_state.setdefault("speech_native_benchmark_results", None)
    st.session_state.setdefault("speech_native_benchmark_summary", None)
    st.session_state.setdefault("speech_native_model_results", None)
    st.session_state.setdefault("speech_native_model_summary", None)
    st.session_state.setdefault("runtime_test_mode", "v0.5_agent_only")


def _customer_options() -> list[str]:
    return load_customers()["customer_id"].tolist()


def _safe_read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def _csv_value(value: object) -> object:
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=True)
    return value


def _append_output_row(path: Path, fieldnames: list[str], row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not path.exists() or path.stat().st_size <= 1
    with path.open("a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        if write_header:
            writer.writeheader()
        writer.writerow({field: _csv_value(row.get(field, "")) for field in fieldnames})


def _series_as_bool(series: pd.Series) -> pd.Series:
    return series.astype(str).str.strip().str.lower().isin({"true", "1", "yes"})


def _persist_chat_outputs(trace: dict, customer_id: str, user_message: str) -> None:
    _append_output_row(
        OUTPUT_DIR / "conversation_logs.csv",
        CONVERSATION_LOG_FIELDS,
        {
            "created_at": datetime.utcnow().replace(microsecond=0).isoformat(),
            "conversation_id": trace.get("memory", {}).get("conversation_id", ""),
            "customer_id": customer_id,
            "user_message": user_message,
            "assistant_response": trace.get("assistant_response", ""),
            "previous_state": trace.get("previous_state", ""),
            "current_state": trace.get("current_state", ""),
            "intent": trace.get("intent_result", {}).get("intent", ""),
            "risk_level": trace.get("risk_result", {}).get("risk_level", ""),
            "escalated": bool(trace.get("escalation_ticket")),
            "tool_calls": trace.get("tool_calls", []),
        },
    )

    summary = trace.get("tool_results", {}).get("call_summary")
    if isinstance(summary, dict) and summary.get("success"):
        _append_output_row(OUTPUT_DIR / "call_summaries.csv", CALL_SUMMARY_FIELDS, summary)

    ticket = trace.get("escalation_ticket")
    if isinstance(ticket, dict) and ticket.get("success"):
        _append_output_row(OUTPUT_DIR / "human_review_cases.csv", HUMAN_REVIEW_FIELDS, ticket)


def _rerun() -> None:
    if hasattr(st, "rerun"):
        st.rerun()
    else:
        st.experimental_rerun()


def _safe_invalidate_import_caches() -> None:
    try:
        importlib.invalidate_caches()
    except KeyError:
        # Streamlit's watcher can leave a transient stale importer entry during reload.
        pass


def _evaluation_runner():
    _safe_invalidate_import_caches()
    importlib.reload(intent_classifier)
    importlib.reload(conversation_memory)
    importlib.reload(response_generator)
    importlib.reload(state_machine)
    importlib.reload(orchestrator)
    importlib.reload(data_loader)
    importlib.reload(eval_metrics)
    return importlib.reload(eval_runner)


def _llm_rag_evaluation_runner():
    _safe_invalidate_import_caches()
    importlib.reload(orchestrator)
    importlib.reload(data_loader)
    return importlib.reload(llm_rag_eval_runner)


def _agent_evaluation_runner():
    _safe_invalidate_import_caches()
    importlib.reload(orchestrator)
    importlib.reload(data_loader)
    return importlib.reload(agent_eval_runner)


def _voice_evaluation_runner():
    _safe_invalidate_import_caches()
    importlib.reload(orchestrator)
    importlib.reload(data_loader)
    return importlib.reload(voice_eval_runner)


def _realtime_voice_evaluation_runner():
    _safe_invalidate_import_caches()
    importlib.reload(orchestrator)
    importlib.reload(data_loader)
    return importlib.reload(realtime_voice_eval)


def _streaming_stt_evaluation_runner():
    _safe_invalidate_import_caches()
    importlib.reload(orchestrator)
    importlib.reload(data_loader)
    return importlib.reload(streaming_stt_eval)


def _streaming_conversation_evaluation_runner():
    _safe_invalidate_import_caches()
    importlib.reload(orchestrator)
    importlib.reload(conversation_memory)
    importlib.reload(data_loader)
    return importlib.reload(streaming_conversation_eval)


def _voice_benchmark_runner():
    _safe_invalidate_import_caches()
    importlib.reload(benchmark_stt_providers)
    importlib.reload(benchmark_tts_providers)
    importlib.reload(voice_benchmark_factory)
    return importlib.reload(openai_baseline_runner)


def _speech_native_benchmark_runner():
    _safe_invalidate_import_caches()
    importlib.reload(orchestrator)
    return importlib.reload(speech_native_benchmark_runner)


def _handle_user_message(**kwargs):
    _safe_invalidate_import_caches()
    module = importlib.reload(orchestrator)
    return module.handle_user_message(**kwargs)


def _handle_voice_turn(**kwargs):
    _safe_invalidate_import_caches()
    # Keep manual Voice Demo runs aligned with the current formatting and TTS code.
    importlib.reload(voice_formatting)
    importlib.reload(voice_tts)
    module = importlib.reload(voice_orchestrator)
    return module.handle_voice_turn(**kwargs)


def _realtime_voice_orchestrator():
    _safe_invalidate_import_caches()
    importlib.reload(voice_formatting)
    importlib.reload(voice_tts)
    module = importlib.import_module("src.realtime_voice.realtime_orchestrator")
    return importlib.reload(module)


def _streaming_voice_orchestrator():
    _safe_invalidate_import_caches()
    importlib.reload(voice_formatting)
    importlib.reload(voice_tts)
    module = importlib.import_module("src.streaming_voice.streaming_orchestrator")
    return importlib.reload(module)


class _ManualTranscriptSTTClient:
    def __init__(self, transcript: str) -> None:
        self._transcript = transcript

    def transcribe(self, audio_path: Path | str) -> dict:
        return {
            "success": True,
            "provider": "manual_override",
            "model": "manual_override",
            "language": "vi",
            "transcript": self._transcript,
        }


def _audio_filename_for_source(source: object, fallback_prefix: str = "realtime_turn") -> str:
    source_name = str(getattr(source, "name", "") or "").strip()
    if source_name:
        return source_name

    mime_type = str(getattr(source, "type", "") or "").strip().lower()
    mime_suffixes = {
        "audio/wav": ".wav",
        "audio/wave": ".wav",
        "audio/x-wav": ".wav",
        "audio/mpeg": ".mp3",
        "audio/mp3": ".mp3",
        "audio/mp4": ".m4a",
        "audio/x-m4a": ".m4a",
        "audio/aac": ".aac",
        "audio/webm": ".webm",
        "audio/ogg": ".ogg",
    }
    return f"{fallback_prefix}{mime_suffixes.get(mime_type, '.wav')}"


def _render_browser_audio_recorder() -> None:
    components.html(
        """
        <div style="border:1px solid #d9d9d9;border-radius:8px;padding:12px;margin:8px 0 16px 0;">
          <div style="font-weight:600;margin-bottom:6px;">Browser audio recorder</div>
          <div style="font-size:0.95rem;color:#555;margin-bottom:10px;">
            Record in the browser, listen again, then download the file and upload it into the short-turn audio box.
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px;">
            <button id="startBtn" type="button">Start recording</button>
            <button id="stopBtn" type="button" disabled>Stop recording</button>
            <a id="downloadLink" href="#" download="realtime_voice_test.webm" style="pointer-events:none;opacity:0.5;text-decoration:none;">
              <button id="downloadBtn" type="button" disabled>Save audio file</button>
            </a>
          </div>
          <div id="status" style="font-size:0.9rem;color:#444;margin-bottom:10px;">Recorder idle.</div>
          <audio id="player" controls style="width:100%;"></audio>
        </div>
        <script>
          const startBtn = document.getElementById("startBtn");
          const stopBtn = document.getElementById("stopBtn");
          const downloadBtn = document.getElementById("downloadBtn");
          const downloadLink = document.getElementById("downloadLink");
          const status = document.getElementById("status");
          const player = document.getElementById("player");

          let mediaRecorder = null;
          let chunks = [];
          let currentStream = null;

          async function startRecording() {
            try {
              currentStream = await navigator.mediaDevices.getUserMedia({ audio: true });
              const mimeType = MediaRecorder.isTypeSupported("audio/webm") ? "audio/webm" : "";
              mediaRecorder = new MediaRecorder(currentStream, mimeType ? { mimeType } : undefined);
              chunks = [];

              mediaRecorder.ondataavailable = (event) => {
                if (event.data && event.data.size > 0) {
                  chunks.push(event.data);
                }
              };

              mediaRecorder.onstop = () => {
                const blob = new Blob(chunks, { type: mediaRecorder.mimeType || "audio/webm" });
                const audioUrl = URL.createObjectURL(blob);
                player.src = audioUrl;
                downloadLink.href = audioUrl;
                downloadLink.download = "realtime_voice_test.webm";
                downloadLink.style.pointerEvents = "auto";
                downloadLink.style.opacity = "1";
                downloadBtn.disabled = false;
                status.textContent = "Recording ready. Use play to review it, then save the file and upload it above.";
                if (currentStream) {
                  currentStream.getTracks().forEach(track => track.stop());
                }
              };

              mediaRecorder.start();
              startBtn.disabled = true;
              stopBtn.disabled = false;
              downloadBtn.disabled = true;
              downloadLink.removeAttribute("href");
              downloadLink.style.pointerEvents = "none";
              downloadLink.style.opacity = "0.5";
              status.textContent = "Recording...";
            } catch (error) {
              status.textContent = "Microphone access failed. Check browser permission and try again.";
            }
          }

          function stopRecording() {
            if (mediaRecorder && mediaRecorder.state !== "inactive") {
              mediaRecorder.stop();
            }
            startBtn.disabled = false;
            stopBtn.disabled = true;
          }

          startBtn.addEventListener("click", startRecording);
          stopBtn.addEventListener("click", stopRecording);
        </script>
        """,
        height=260,
    )


def _agent_trace_display(trace: dict) -> dict:
    agent_output = trace.get("agent_output") or {}
    response_plan = trace.get("agent_response_plan") or {}
    compliance_result = trace.get("compliance_agent_result") or {}
    compliance_findings = compliance_result.get("final_response_review", {}).get("findings", [])
    plan_findings = compliance_result.get("response_plan_review", {}).get("findings", [])
    blocked_actions = _unique_list(
        list(response_plan.get("blocked_actions") or [])
        + list(response_plan.get("blocked_claims") or [])
        + list(compliance_result.get("blocked_behaviors") or [])
    )
    required_tools = response_plan.get("required_tools") or response_plan.get("required_sources") or []

    return {
        "USE_AGENTS": os.getenv("USE_AGENTS", "false"),
        "agent_layer_enabled": bool(agent_output.get("enabled")),
        "selected_agent": trace.get("selected_agent"),
        "routing_reason": trace.get("agent_route_reason"),
        "response_plan": response_plan,
        "required_tools": list(required_tools),
        "actual_tool_calls": list(trace.get("tool_calls") or []),
        "blocked_actions": blocked_actions,
        "compliance_agent_result": {
            "status": compliance_result.get("status"),
            "passed": compliance_result.get("passed"),
            "escalation_required": compliance_result.get("escalation_required"),
            "recommended_action": compliance_result.get("recommended_action"),
            "plan_findings": plan_findings,
            "final_response_findings": compliance_findings,
        },
    }


def _unique_list(values: list) -> list:
    seen = set()
    unique = []
    for value in values:
        if value in {None, ""}:
            continue
        text = str(value)
        if text not in seen:
            seen.add(text)
            unique.append(text)
    return unique


def _apply_runtime_test_mode(mode_key: str) -> dict:
    mode = RUNTIME_TEST_MODES.get(mode_key, RUNTIME_TEST_MODES["v0.5_agent_only"])
    for name, value in mode["flags"].items():
        os.environ[name] = value
    return mode


def _render_runtime_mode_panel(location_key: str) -> None:
    _ensure_session_state()
    selected_mode = st.selectbox(
        "Runtime test mode",
        list(RUNTIME_TEST_MODES),
        format_func=lambda key: RUNTIME_TEST_MODES[key]["label"],
        key=f"runtime_test_mode_{location_key}",
        index=list(RUNTIME_TEST_MODES).index(st.session_state.runtime_test_mode),
    )
    st.session_state.runtime_test_mode = selected_mode
    mode = _apply_runtime_test_mode(selected_mode)

    flag_cols = st.columns(4)
    flag_cols[0].metric("USE_AGENTS", os.getenv("USE_AGENTS", "false"))
    flag_cols[1].metric("USE_RAG", os.getenv("USE_RAG", "false"))
    flag_cols[2].metric("USE_LLM", os.getenv("USE_LLM", "false"))
    flag_cols[3].metric("Mode", mode["label"])
    st.caption(mode["description"])


def _runtime_mode_status() -> dict:
    mode_key = st.session_state.get("runtime_test_mode", "v0.5_agent_only")
    mode = _apply_runtime_test_mode(mode_key)
    return {
        "mode": mode["label"],
        "USE_AGENTS": os.getenv("USE_AGENTS", "false"),
        "USE_RAG": os.getenv("USE_RAG", "false"),
        "USE_LLM": os.getenv("USE_LLM", "false"),
    }


def render_chat_demo() -> None:
    _ensure_session_state()
    st.subheader("Chat Demo")
    _render_runtime_mode_panel("chat")
    with st.expander("Manual v0.5 agent test cases", expanded=False):
        agent_cases = data_loader.load_agent_evaluation_cases()
        st.dataframe(
            agent_cases[
                [
                    "eval_id",
                    "test_category",
                    "customer_id",
                    "input_message",
                    "initial_state",
                    "expected_agent",
                    "expected_action",
                ]
            ],
            use_container_width=True,
        )
    customers = _customer_options()
    scenarios = load_conversation_scenarios()

    col_a, col_b, col_c = st.columns([1, 2, 1])
    with col_a:
        customer_id = st.selectbox("Customer", customers, key="chat_customer_id")
    with col_b:
        scenario_names = ["Manual message"] + scenarios["scenario_name"].tolist()
        selected_scenario = st.selectbox("Scenario", scenario_names)
    with col_c:
        if st.button("Reset Chat"):
            st.session_state.conversation_id = f"CONV_{uuid4().hex[:8].upper()}"
            st.session_state.current_state = states.START
            st.session_state.messages = []
            st.session_state.conversation_memory = None
            st.session_state.latest_trace = None

    suggested_message = ""
    if selected_scenario != "Manual message":
        scenario = scenarios[scenarios["scenario_name"] == selected_scenario].iloc[0]
        customer_id = scenario["customer_id"]
        suggested_message = scenario["opening_user_message"]
        st.info(
            f"{scenario['scenario_name']} | Customer: {customer_id} | "
            f"Use case: {scenario['use_case']} | Expected: {scenario['expected_start_state']}"
        )
        st.caption(f"Demo definition: {scenario['scenario_notes']}")
        demo_script = FOUR_TURN_DEMO_SCRIPTS.get(scenario["scenario_id"])
        if demo_script:
            with st.expander("Suggested 4-turn script", expanded=True):
                st.dataframe(
                    pd.DataFrame(
                        {
                            "Turn": range(1, len(demo_script) + 1),
                            "Customer message": demo_script,
                        }
                    ),
                    use_container_width=True,
                )

    for message in st.session_state.messages:
        role = "Customer" if message["role"] == "user" else "Assistant"
        with st.container():
            st.markdown(f"**{role}**")
            st.write(message["content"])

    with st.form("chat_form", clear_on_submit=True):
        user_message = st.text_input("Message", value=suggested_message)
        submitted = st.form_submit_button("Send")

    if submitted and user_message.strip():
        trace = _handle_user_message(
            conversation_id=st.session_state.conversation_id,
            customer_id=customer_id,
            user_message=user_message,
            current_state=st.session_state.current_state,
            conversation_history=st.session_state.messages,
            memory=st.session_state.conversation_memory,
        )
        st.session_state.current_state = trace["current_state"]
        st.session_state.conversation_memory = trace.get("memory")
        st.session_state.latest_trace = trace
        st.session_state.messages.append({"role": "user", "content": user_message})
        st.session_state.messages.append({"role": "assistant", "content": trace["assistant_response"]})
        if trace.get("escalation_ticket"):
            st.session_state.human_review_cases.append(trace["escalation_ticket"])
        _persist_chat_outputs(trace, customer_id, user_message)
        _rerun()

    trace = st.session_state.latest_trace
    metrics = st.columns(5)
    metrics[0].metric("State", st.session_state.current_state)
    metrics[1].metric("Intent", trace.get("intent_result", {}).get("intent", "-") if trace else "-")
    metrics[2].metric("Risk", trace.get("risk_result", {}).get("risk_level", "-") if trace else "-")
    metrics[3].metric("Escalation", "Yes" if trace and trace.get("escalation_ticket") else "No")
    metrics[4].metric("Tools", len(trace.get("tool_calls", [])) if trace else 0)

    if trace:
        with st.expander("Latest Trace", expanded=True):
            st.write("Tool calls")
            st.dataframe(pd.DataFrame({"tool_call": trace["tool_calls"]}), use_container_width=True)
            retrieved_policies = trace.get("retrieved_policies") or {}
            llm_output = trace.get("llm_output") or trace.get("llm_result") or {}
            agent_trace = _agent_trace_display(trace)
            st.json(
                {
                    "previous_state": trace["previous_state"],
                    "current_state": trace["current_state"],
                    "intent_result": trace["intent_result"],
                    "risk_result": trace["risk_result"],
                    "nba_result": trace["nba_result"],
                    "rag_enabled": bool(retrieved_policies.get("enabled")),
                    "llm_enabled": bool(llm_output.get("enabled")),
                    "agent_trace": agent_trace,
                    "grounding_notes": llm_output.get("grounding_notes"),
                    "used_policy_ids": llm_output.get("used_policy_ids", []),
                    "guardrail_result": trace["guardrail_result"],
                    "memory": trace.get("memory"),
                }
            )


def render_voice_demo() -> None:
    _ensure_session_state()
    st.subheader("Voice Demo")
    _render_runtime_mode_panel("voice")
    customers = _customer_options()
    voice_cases = data_loader.load_voice_evaluation_cases()

    col_a, col_b = st.columns([1, 2])
    with col_a:
        customer_id = st.selectbox("Customer", customers, key="voice_customer_id")
    with col_b:
        case_names = ["Manual upload"] + [
            f"{row.eval_id} | {row.test_category} | {row.input_text}" for row in voice_cases.itertuples()
        ]
        selected_case = st.selectbox("Voice scenario", case_names, key="voice_scenario")

    suggested_transcript = ""
    initial_state = st.session_state.current_state
    if selected_case != "Manual upload":
        eval_id = selected_case.split(" | ", 1)[0]
        row = voice_cases[voice_cases["eval_id"] == eval_id].iloc[0]
        customer_id = row["customer_id"]
        suggested_transcript = row["input_text"]
        initial_state = row["initial_state"]
        st.info(
            f"Expected agent/text flow: intent={row['expected_intent']} | "
            f"state={row['expected_state']} | escalation={row['expected_escalation']}"
        )

    upload = st.file_uploader("Upload Vietnamese audio", type=["wav", "mp3", "m4a", "webm"], key="voice_upload")
    recorded_audio = None
    if hasattr(st, "audio_input"):
        recorded_audio = st.audio_input("Record Vietnamese audio", key="voice_recording")
    transcript_override = st.text_area(
        "Optional transcript override for manual testing",
        value=suggested_transcript,
        help="Use this to test the Vietnamese voice flow without making a live STT call.",
    )

    if st.button("Run Voice Turn"):
        audio_source = recorded_audio or upload
        audio_bytes = audio_source.getvalue() if audio_source is not None else None
        audio_name = getattr(audio_source, "name", "voice_input.wav") if audio_source is not None else None
        result = _handle_voice_turn(
            conversation_id=st.session_state.conversation_id,
            customer_id=customer_id,
            current_state=initial_state,
            conversation_history=st.session_state.messages,
            memory=st.session_state.conversation_memory,
            audio_bytes=audio_bytes,
            audio_filename=audio_name,
            transcript_text=transcript_override.strip() or None,
        )
        st.session_state.latest_voice_result = result
        if result.get("success"):
            trace = result["trace"]
            st.session_state.latest_trace = trace
            st.session_state.current_state = trace["current_state"]
            st.session_state.conversation_memory = trace.get("memory")
            st.session_state.messages.append({"role": "user", "content": result["transcript"]})
            st.session_state.messages.append({"role": "assistant", "content": result["assistant_response"]})
        else:
            st.error(result.get("message") or result.get("error_code"))

    result = st.session_state.get("latest_voice_result")
    if result:
        st.write("Transcript")
        st.info(result.get("transcript", ""))
        st.write("Vietnamese assistant response")
        st.success(result.get("assistant_response", ""))
        if result.get("output_audio_path"):
            st.audio(result["output_audio_path"])

        trace = result.get("trace") or {}
        trace_cols = st.columns(4)
        trace_cols[0].metric("Selected Agent", trace.get("selected_agent") or "-")
        trace_cols[1].metric("State", trace.get("current_state") or "-")
        trace_cols[2].metric("Escalation", "Yes" if trace.get("escalation_ticket") else "No")
        trace_cols[3].metric("Guardrail", "Pass" if (trace.get("guardrail_result") or {}).get("passed") else "Review")
        st.write("Agent trace")
        st.json(_agent_trace_display(trace) if trace else {})
        st.write("Guardrail result")
        st.json(trace.get("guardrail_result") or {})
        st.write("Voice result")
        st.json({key: value for key, value in result.items() if key not in {"trace", "output_audio_base64"}})


def _build_realtime_voice_session(
    *,
    customer_id: str,
    initial_state: str,
    scenario_label: str,
) -> RealtimeVoiceSession:
    existing = st.session_state.get("realtime_voice_session")
    session_key = {
        "customer_id": customer_id,
        "initial_state": initial_state,
        "scenario_label": scenario_label,
        "conversation_id": st.session_state.conversation_id,
    }
    if (
        isinstance(existing, RealtimeVoiceSession)
        and st.session_state.get("realtime_voice_session_key") == session_key
    ):
        return existing

    session = RealtimeVoiceSession(
        conversation_id=st.session_state.conversation_id,
        customer_id=customer_id,
        current_state=st.session_state.current_state if st.session_state.messages else initial_state,
        conversation_history=list(st.session_state.messages),
        memory=st.session_state.conversation_memory,
    )
    st.session_state.realtime_voice_session = session
    st.session_state.realtime_voice_session_key = session_key
    return session


def _sync_realtime_result(result: dict, session: RealtimeVoiceSession) -> None:
    st.session_state.latest_realtime_voice_result = result
    if not result.get("success"):
        return

    trace = result.get("trace") or {}
    st.session_state.latest_trace = trace
    st.session_state.current_state = trace.get("current_state", st.session_state.current_state)
    st.session_state.conversation_memory = trace.get("memory")
    st.session_state.messages = list(session.conversation_history)


def _build_streaming_voice_session(
    *,
    customer_id: str,
    initial_state: str,
    scenario_label: str,
) -> StreamingVoiceSession:
    existing = st.session_state.get("streaming_voice_session")
    session_key = {
        "customer_id": customer_id,
        "initial_state": initial_state,
        "scenario_label": scenario_label,
        "conversation_id": st.session_state.conversation_id,
    }
    if (
        isinstance(existing, StreamingVoiceSession)
        and st.session_state.get("streaming_voice_session_key") == session_key
    ):
        return existing

    session = StreamingVoiceSession(
        conversation_id=st.session_state.conversation_id,
        customer_id=customer_id,
        current_state=st.session_state.current_state if st.session_state.messages else initial_state,
        conversation_history=list(st.session_state.messages),
        memory=st.session_state.conversation_memory,
    )
    st.session_state.streaming_voice_session = session
    st.session_state.streaming_voice_session_key = session_key
    st.session_state.streaming_stt_client = None
    st.session_state.streaming_chunk_plan = []
    return session


def _sync_streaming_result(result: dict, session: StreamingVoiceSession) -> None:
    st.session_state.latest_streaming_voice_result = result
    if not result.get("success"):
        return

    trace = result.get("trace") or {}
    st.session_state.latest_trace = trace
    st.session_state.current_state = trace.get("current_state", st.session_state.current_state)
    st.session_state.conversation_memory = trace.get("memory")
    st.session_state.messages = list(session.conversation_history)


def _build_barge_in_session(
    *,
    customer_id: str,
    initial_state: str,
    scenario_label: str,
) -> BargeInSession:
    existing = st.session_state.get("barge_in_session")
    session_key = {
        "customer_id": customer_id,
        "initial_state": initial_state,
        "scenario_label": scenario_label,
        "conversation_id": st.session_state.conversation_id,
    }
    if (
        isinstance(existing, BargeInSession)
        and st.session_state.get("barge_in_session_key") == session_key
    ):
        return existing

    streaming_session = StreamingVoiceSession(
        conversation_id=st.session_state.conversation_id,
        customer_id=customer_id,
        current_state=st.session_state.current_state if st.session_state.messages else initial_state,
        conversation_history=list(st.session_state.messages),
        memory=st.session_state.conversation_memory,
    )
    session = create_barge_in_session(streaming_session)
    st.session_state.barge_in_session = session
    st.session_state.barge_in_session_key = session_key
    st.session_state.barge_in_stt_client = None
    st.session_state.barge_in_chunk_plan = []
    return session


def _sync_barge_in_result(result: dict, session: BargeInSession) -> None:
    st.session_state.latest_barge_in_result = result
    if not result.get("success"):
        return

    trace = result.get("trace") or {}
    st.session_state.latest_trace = trace
    st.session_state.current_state = trace.get("current_state", st.session_state.current_state)
    st.session_state.conversation_memory = trace.get("memory")
    st.session_state.messages = list(session.streaming_session.conversation_history)


def _build_streaming_partials(text: str, chunk_count: int) -> list[str]:
    cleaned = " ".join(str(text or "").split())
    if not cleaned:
        return []
    words = cleaned.split(" ")
    bounded_chunks = max(1, min(int(chunk_count or 1), len(words)))
    partials = []
    for index in range(1, bounded_chunks + 1):
        end = max(index, round((len(words) * index) / bounded_chunks))
        partials.append(" ".join(words[:end]).strip())
    return partials


def render_realtime_voice_prototype() -> None:
    _ensure_session_state()
    st.subheader("Realtime Voice Prototype")
    st.caption("Near-real-time short-turn prototype using recorded Vietnamese turns. This keeps the existing governed copilot path and does not use full WebRTC.")
    st.info("Current prototype mode: short recorded turn in, one assistant turn out. This is near-real-time and half-duplex, not a full duplex live conversation yet.")
    _render_runtime_mode_panel("realtime_voice")

    customers = _customer_options()
    voice_cases = data_loader.load_voice_evaluation_cases()

    selection_cols = st.columns([1, 2, 1])
    with selection_cols[0]:
        customer_id = st.selectbox("Customer", customers, key="realtime_voice_customer_id")
    with selection_cols[1]:
        case_names = ["Manual short turn"] + [
            f"{row.eval_id} | {row.test_category} | {row.input_text}" for row in voice_cases.itertuples()
        ]
        selected_case = st.selectbox("Scenario", case_names, key="realtime_voice_scenario")
    with selection_cols[2]:
        if st.button("Reset Realtime Session"):
            st.session_state.realtime_voice_session = None
            st.session_state.realtime_voice_session_key = None
            st.session_state.latest_realtime_voice_result = None
            st.session_state.latest_trace = None
            st.session_state.conversation_id = f"CONV_{uuid4().hex[:8].upper()}"
            st.session_state.current_state = states.START
            st.session_state.messages = []
            st.session_state.conversation_memory = None
            _rerun()

    suggested_transcript = ""
    initial_state = st.session_state.current_state
    if selected_case != "Manual short turn":
        eval_id = selected_case.split(" | ", 1)[0]
        row = voice_cases[voice_cases["eval_id"] == eval_id].iloc[0]
        customer_id = row["customer_id"]
        suggested_transcript = row["input_text"]
        initial_state = row["initial_state"]
        st.info(
            f"Expected flow: intent={row['expected_intent']} | "
            f"state={row['expected_state']} | escalation={row['expected_escalation']}"
        )

    session = _build_realtime_voice_session(
        customer_id=customer_id,
        initial_state=initial_state,
        scenario_label=selected_case,
    )

    audio_cols = st.columns([2, 2])
    with audio_cols[0]:
        recorded_audio = st.audio_input("Record short Vietnamese turn", key="realtime_voice_recording") if hasattr(st, "audio_input") else None
    with audio_cols[1]:
        upload = st.file_uploader(
            "Or upload short-turn audio",
            type=["wav", "mp3", "m4a", "webm"],
            key="realtime_voice_upload",
        )
    if not hasattr(st, "audio_input"):
        st.warning("This Streamlit version does not support native audio recording in the app. Use the browser recorder below, save the file, then upload it into the short-turn audio box.")
        _render_browser_audio_recorder()

    audio_source = recorded_audio or upload
    if audio_source is not None:
        audio_bytes = audio_source.getvalue()
        st.audio(audio_bytes, format=getattr(audio_source, "type", None) or "audio/wav")
        save_cols = st.columns([1, 2])
        with save_cols[0]:
            save_audio = st.button("Save Customer Audio", key="save_realtime_customer_audio")
        with save_cols[1]:
            st.caption("Saves the current recorded/uploaded customer turn under `data/outputs/voice/realtime_manual_inputs/`.")
        if save_audio:
            saved_path = save_audio_bytes(
                audio_bytes,
                filename=_audio_filename_for_source(
                    audio_source,
                    fallback_prefix=f"{session.session_id}_customer_turn",
                ),
                output_dir=OUTPUT_DIR / "voice" / "realtime_manual_inputs",
            )
            st.session_state.latest_realtime_saved_audio_path = str(saved_path)
            st.success(f"Saved customer audio to {saved_path}")

    if st.session_state.get("latest_realtime_saved_audio_path"):
        st.caption(f"Latest saved customer audio: {st.session_state.latest_realtime_saved_audio_path}")

    transcript_override = st.text_area(
        "Optional transcript override",
        value=suggested_transcript,
        help="Use this to test the realtime prototype without making a live STT call.",
        key="realtime_voice_transcript_override",
    )

    control_cols = st.columns(3)
    with control_cols[0]:
        run_turn = st.button("Run Realtime Turn")
    with control_cols[1]:
        st.metric("Session", session.session_id)
    with control_cols[2]:
        st.metric("Current State", session.current_state)

    if run_turn:
        audio_bytes = audio_source.getvalue() if audio_source is not None else None
        transcript_text = transcript_override.strip()
        if not audio_bytes and not transcript_text:
            st.error("Provide a recorded/uploaded turn or a transcript override.")
        else:
            session.memory = st.session_state.conversation_memory
            session.conversation_history = list(st.session_state.messages)
            session.current_state = st.session_state.current_state if st.session_state.messages else initial_state
            if audio_bytes:
                session.add_audio_chunk(
                    audio_bytes,
                    mime_type=getattr(audio_source, "type", None) or "audio/wav",
                )
            elif transcript_text:
                session.add_audio_chunk(
                    f"synthetic-realtime-turn::{session.session_id}".encode("utf-8"),
                    mime_type="audio/wav",
                )
            realtime_module = _realtime_voice_orchestrator()
            result = realtime_module.finalize_realtime_turn(
                session=session,
                manual_stop=True,
                stt_client=_ManualTranscriptSTTClient(transcript_text) if transcript_text else None,
            )
            _sync_realtime_result(result, session)
            if result.get("success"):
                st.success("Realtime voice turn completed.")
            else:
                st.error(result.get("error_code") or result.get("status") or "Realtime voice turn failed.")

    result = st.session_state.get("latest_realtime_voice_result")
    if not result:
        return

    transcript_cols = st.columns(2)
    with transcript_cols[0]:
        st.write("Transcript")
        st.info(result.get("transcript", ""))
    with transcript_cols[1]:
        st.write("Vietnamese assistant response")
        st.success(result.get("assistant_response", ""))

    if result.get("output_audio_path"):
        st.audio(result["output_audio_path"])

    trace = result.get("trace") or {}
    top_metrics = st.columns(4)
    top_metrics[0].metric("Selected Agent", trace.get("selected_agent") or "-")
    top_metrics[1].metric("Escalation", "Yes" if trace.get("escalation_ticket") else "No")
    top_metrics[2].metric("Guardrail", "Pass" if (trace.get("guardrail_result") or {}).get("passed") else "Review")
    top_metrics[3].metric("Turn Status", result.get("status") or "-")

    latency = result.get("latency") or {}
    latency_cols = st.columns(4)
    latency_cols[0].metric("STT latency", f"{latency.get('stt_ms', 0)} ms")
    latency_cols[1].metric("Agent latency", f"{latency.get('agent_ms', 0)} ms")
    latency_cols[2].metric("TTS latency", f"{latency.get('tts_ms', 0)} ms")
    latency_cols[3].metric("Total latency", f"{latency.get('total_ms', 0)} ms")

    st.write("Conversation transcript")
    history_rows = [
        {"role": "Customer" if item.get("role") == "user" else "Assistant", "content": item.get("content", "")}
        for item in session.conversation_history
    ]
    st.dataframe(pd.DataFrame(history_rows), use_container_width=True)

    detail_cols = st.columns(2)
    with detail_cols[0]:
        st.write("Agent trace")
        st.json(_agent_trace_display(trace) if trace else {})
    with detail_cols[1]:
        st.write("Guardrail and escalation")
        st.json(
            {
                "guardrail_result": trace.get("guardrail_result") or {},
                "escalation_ticket": trace.get("escalation_ticket") or {},
                "turn_detection": result.get("turn_detection") or {},
            }
        )

    with st.expander("Realtime result details", expanded=False):
        st.json(
            {
                "session": session.snapshot(),
                "voice_result": {key: value for key, value in result.items() if key not in {"trace", "output_audio_base64"}},
            }
        )


def render_streaming_stt_demo() -> None:
    _ensure_session_state()
    st.subheader("Streaming STT Demo")
    st.caption("Near-streaming simulation for v1.3. Partial transcript text is shown before the final transcript is sent to the governed copilot.")
    st.info("Current mode: streaming transcript preview first, then one explicit final send to the existing copilot. No barge-in and no duplex audio yet.")
    _render_runtime_mode_panel("streaming_stt")

    customers = _customer_options()
    voice_cases = data_loader.load_voice_evaluation_cases()

    selection_cols = st.columns([1, 2, 1])
    with selection_cols[0]:
        customer_id = st.selectbox("Customer", customers, key="streaming_voice_customer_id")
    with selection_cols[1]:
        case_names = ["Manual streaming simulation"] + [
            f"{row.eval_id} | {row.test_category} | {row.input_text}" for row in voice_cases.itertuples()
        ]
        selected_case = st.selectbox("Scenario", case_names, key="streaming_voice_scenario")
    with selection_cols[2]:
        if st.button("Reset Streaming Session"):
            st.session_state.streaming_voice_session = None
            st.session_state.streaming_voice_session_key = None
            st.session_state.streaming_stt_client = None
            st.session_state.latest_streaming_voice_result = None
            st.session_state.streaming_chunk_plan = []
            st.session_state.latest_trace = None
            st.session_state.conversation_id = f"CONV_{uuid4().hex[:8].upper()}"
            st.session_state.current_state = states.START
            st.session_state.messages = []
            st.session_state.conversation_memory = None
            _rerun()

    suggested_transcript = ""
    initial_state = st.session_state.current_state
    if selected_case != "Manual streaming simulation":
        eval_id = selected_case.split(" | ", 1)[0]
        row = voice_cases[voice_cases["eval_id"] == eval_id].iloc[0]
        customer_id = row["customer_id"]
        suggested_transcript = row["input_text"]
        initial_state = row["initial_state"]
        st.info(
            f"Expected flow: intent={row['expected_intent']} | "
            f"state={row['expected_state']} | escalation={row['expected_escalation']}"
        )

    session = _build_streaming_voice_session(
        customer_id=customer_id,
        initial_state=initial_state,
        scenario_label=selected_case,
    )

    audio_cols = st.columns([2, 2])
    with audio_cols[0]:
        recorded_audio = st.audio_input("Record short Vietnamese turn", key="streaming_voice_recording") if hasattr(st, "audio_input") else None
    with audio_cols[1]:
        upload = st.file_uploader(
            "Or upload short-turn audio",
            type=["wav", "mp3", "m4a", "webm"],
            key="streaming_voice_upload",
        )
    if not hasattr(st, "audio_input"):
        st.warning("This Streamlit version does not support native audio recording in the app. Use the browser recorder below, save the file, then upload it into the short-turn audio box.")
        _render_browser_audio_recorder()

    audio_source = recorded_audio or upload
    if audio_source is not None:
        audio_bytes = audio_source.getvalue()
        st.audio(audio_bytes, format=getattr(audio_source, "type", None) or "audio/wav")
        if st.button("Save Streaming Audio", key="save_streaming_customer_audio"):
            saved_path = save_audio_bytes(
                audio_bytes,
                filename=_audio_filename_for_source(
                    audio_source,
                    fallback_prefix=f"{session.session_id}_streaming_turn",
                ),
                output_dir=OUTPUT_DIR / "voice" / "streaming_manual_inputs",
            )
            st.success(f"Saved customer audio to {saved_path}")

    transcript_text = st.text_area(
        "Streaming transcript seed",
        value=suggested_transcript,
        help="This text is split into partial transcript updates for the v1.3 streaming STT simulation.",
        key="streaming_voice_transcript_seed",
    )
    chunk_count = st.slider("Chunk count", min_value=1, max_value=8, value=3, key="streaming_voice_chunk_count")

    control_cols = st.columns(4)
    with control_cols[0]:
        prepare_stream = st.button("Prepare Stream")
    with control_cols[1]:
        simulate_stream = st.button("Simulate Streaming Chunks")
    with control_cols[2]:
        send_final = st.button("Send Final Transcript to Copilot")
    with control_cols[3]:
        st.metric("Session", session.session_id)

    if prepare_stream:
        final_text = transcript_text.strip()
        if not final_text:
            st.error("Provide a transcript seed before preparing the stream.")
        else:
            partials = _build_streaming_partials(final_text, chunk_count)
            st.session_state.streaming_stt_client = SimulatedStreamingSTTClient(
                partials=partials,
                final_text=final_text,
            )
            st.session_state.streaming_chunk_plan = partials
            st.session_state.latest_streaming_voice_result = None
            st.success(f"Prepared {len(partials)} streaming chunk(s).")

    if simulate_stream:
        final_text = transcript_text.strip()
        if not final_text:
            st.error("Provide a transcript seed before simulating the stream.")
        else:
            partials = _build_streaming_partials(final_text, chunk_count)
            st.session_state.streaming_stt_client = SimulatedStreamingSTTClient(
                partials=partials,
                final_text=final_text,
            )
            st.session_state.streaming_chunk_plan = partials
            session.memory = st.session_state.conversation_memory
            session.conversation_history = list(st.session_state.messages)
            session.current_state = st.session_state.current_state if st.session_state.messages else initial_state
            session.transcript_buffer.events.clear()
            session.transcript_buffer.final_text = ""
            session.chunks.clear()
            session.manual_stop_requested = False
            session.status = "idle"
            session.latency = {field_name: 0.0 for field_name in session.latency}
            streaming_module = _streaming_voice_orchestrator()
            for index, partial in enumerate(partials, start=1):
                chunk_bytes = f"streaming-chunk-{index}:{partial}".encode("utf-8")
                streaming_module.process_stream_chunk(
                    session=session,
                    audio_bytes=chunk_bytes,
                    stt_client=st.session_state.streaming_stt_client,
                    mime_type=getattr(audio_source, "type", None) or "audio/wav",
                    duration_ms=250,
                )
            st.success(f"Simulated {len(partials)} partial transcript event(s).")

    if send_final:
        final_text = transcript_text.strip()
        if not final_text:
            st.error("Provide a transcript seed before sending the final transcript.")
        else:
            if st.session_state.streaming_stt_client is None:
                partials = _build_streaming_partials(final_text, chunk_count)
                st.session_state.streaming_stt_client = SimulatedStreamingSTTClient(
                    partials=partials,
                    final_text=final_text,
                )
                st.session_state.streaming_chunk_plan = partials
                if not session.chunks:
                    for index, partial in enumerate(partials, start=1):
                        session.add_audio_chunk(
                            f"streaming-chunk-{index}:{partial}".encode("utf-8"),
                            mime_type=getattr(audio_source, "type", None) or "audio/wav",
                            duration_ms=250,
                        )
                        session.add_partial_transcript(partial)
            session.memory = st.session_state.conversation_memory
            session.conversation_history = list(st.session_state.messages)
            session.current_state = st.session_state.current_state if st.session_state.messages else initial_state
            streaming_module = _streaming_voice_orchestrator()
            result = streaming_module.finalize_stream_turn(
                session=session,
                stt_client=st.session_state.streaming_stt_client,
                manual_stop=True,
            )
            _sync_streaming_result(result, session)
            if result.get("success"):
                st.success("Final transcript sent to the copilot.")
            else:
                st.error(result.get("error_code") or result.get("status") or "Streaming STT finalization failed.")

    partial_cols = st.columns(2)
    with partial_cols[0]:
        st.write("Partial transcript area")
        partial_text = session.transcript_buffer.current_text()
        st.info(partial_text or "No partial transcript yet.")
    with partial_cols[1]:
        st.write("Final transcript")
        final_text = session.transcript_buffer.final_text or "-"
        st.success(final_text)

    plan = st.session_state.get("streaming_chunk_plan") or []
    st.write("Streaming chunk plan")
    if plan:
        st.dataframe(
            pd.DataFrame(
                {
                    "chunk_number": range(1, len(plan) + 1),
                    "partial_text": plan,
                }
            ),
            use_container_width=True,
        )
    else:
        st.info("Prepare or simulate the stream to see chunked partial transcript steps.")

    latency = session.latency_snapshot()
    latency_cols = st.columns(5)
    latency_cols[0].metric("First partial", f"{latency.get('first_partial_transcript_ms', 0)} ms")
    latency_cols[1].metric("Final transcript", f"{latency.get('final_transcript_ms', 0)} ms")
    latency_cols[2].metric("Agent latency", f"{latency.get('agent_ms', 0)} ms")
    latency_cols[3].metric("TTS latency", f"{latency.get('tts_ms', 0)} ms")
    latency_cols[4].metric("Total latency", f"{latency.get('total_ms', 0)} ms")

    result = st.session_state.get("latest_streaming_voice_result")
    if not result:
        with st.expander("Streaming session details", expanded=False):
            st.json(session.snapshot())
        return

    st.write("Assistant response")
    st.success(result.get("assistant_response", ""))
    if result.get("output_audio_path"):
        st.audio(result["output_audio_path"])

    trace = result.get("trace") or {}
    top_metrics = st.columns(4)
    top_metrics[0].metric("Selected Agent", trace.get("selected_agent") or "-")
    top_metrics[1].metric("Escalation", "Yes" if trace.get("escalation_ticket") else "No")
    top_metrics[2].metric("Guardrail", "Pass" if (trace.get("guardrail_result") or {}).get("passed") else "Review")
    top_metrics[3].metric("Turn Status", result.get("status") or "-")

    detail_cols = st.columns(2)
    with detail_cols[0]:
        st.write("Trace")
        st.json(_agent_trace_display(trace) if trace else {})
    with detail_cols[1]:
        st.write("Latency and turn details")
        st.json(
            {
                "latency": result.get("latency") or {},
                "turn_detection": result.get("turn_detection") or {},
                "partial_transcripts": result.get("partial_transcripts") or [],
                "final_transcript_event": result.get("final_transcript_event") or {},
            }
        )

    with st.expander("Streaming result details", expanded=False):
        st.json(
            {
                "session": session.snapshot(),
                "streaming_result": {key: value for key, value in result.items() if key not in {"trace", "output_audio_base64"}},
            }
        )


def render_barge_in_voice_prototype() -> None:
    _ensure_session_state()
    st.subheader("Barge-in Voice Prototype")
    st.caption("v1.4 manual interruption prototype layered over the v1.3 streaming STT path. This keeps the governed fintech copilot unchanged and simulates only the playback interruption control surface.")
    st.info("Current mode: simulate assistant playback, interrupt it manually, capture a new user turn, then send only the new final transcript to the existing copilot. This is a Streamlit prototype, not production duplex audio.")
    _render_runtime_mode_panel("barge_in")

    customers = _customer_options()
    voice_cases = data_loader.load_voice_evaluation_cases()

    selection_cols = st.columns([1, 2, 1])
    with selection_cols[0]:
        customer_id = st.selectbox("Customer", customers, key="barge_in_customer_id")
    with selection_cols[1]:
        case_names = ["Manual barge-in simulation"] + [
            f"{row.eval_id} | {row.test_category} | {row.input_text}" for row in voice_cases.itertuples()
        ]
        selected_case = st.selectbox("Scenario", case_names, key="barge_in_scenario")
    with selection_cols[2]:
        if st.button("Reset Barge-in Session"):
            st.session_state.barge_in_session = None
            st.session_state.barge_in_session_key = None
            st.session_state.barge_in_stt_client = None
            st.session_state.barge_in_chunk_plan = []
            st.session_state.latest_barge_in_result = None
            st.session_state.latest_trace = None
            st.session_state.conversation_id = f"CONV_{uuid4().hex[:8].upper()}"
            st.session_state.current_state = states.START
            st.session_state.messages = []
            st.session_state.conversation_memory = None
            _rerun()

    interruption_seed = ""
    initial_state = st.session_state.current_state
    if selected_case != "Manual barge-in simulation":
        eval_id = selected_case.split(" | ", 1)[0]
        row = voice_cases[voice_cases["eval_id"] == eval_id].iloc[0]
        customer_id = row["customer_id"]
        interruption_seed = row["input_text"]
        initial_state = row["initial_state"]
        st.info(
            f"Expected follow-up flow: intent={row['expected_intent']} | "
            f"state={row['expected_state']} | escalation={row['expected_escalation']}"
        )

    session = _build_barge_in_session(
        customer_id=customer_id,
        initial_state=initial_state,
        scenario_label=selected_case,
    )

    assistant_seed_default = (
        "Dạ, tôi đang giải thích thông tin trong dữ liệu mô phỏng và có thể tiếp tục nếu anh/chị muốn."
    )
    if st.session_state.messages:
        for item in reversed(st.session_state.messages):
            if item.get("role") == "assistant" and item.get("content"):
                assistant_seed_default = item["content"]
                break

    playback_cols = st.columns([2, 1, 1])
    with playback_cols[0]:
        assistant_seed = st.text_area(
            "Assistant playback seed",
            value=assistant_seed_default,
            help="This text represents the assistant message currently being spoken when the user interrupts.",
            key="barge_in_assistant_seed",
        )
    with playback_cols[1]:
        start_playback = st.button("Start Assistant Playback Simulation")
    with playback_cols[2]:
        interrupt_playback = st.button("Interrupt Assistant")

    if start_playback:
        playback_result = start_assistant_playback(
            session=session,
            assistant_response=assistant_seed.strip() or assistant_seed_default,
            audio_path=None,
            trace=st.session_state.latest_trace,
        )
        st.success("Assistant playback simulation started.")
        st.session_state.latest_barge_in_result = {
            "success": True,
            "status": playback_result.get("status"),
            "playback": playback_result.get("playback"),
            "session": playback_result.get("session"),
        }

    if interrupt_playback:
        interruption_result = detect_and_handle_interruption(
            session=session,
            manual_interrupt=True,
        )
        if interruption_result.get("interruption_detected"):
            st.success("Assistant playback marked as interrupted.")
        else:
            st.warning("Assistant is not in speaking state yet. Start playback simulation first.")

    st.write("Assistant response playback area")
    playback_snapshot = session.playback.snapshot()
    playback_metrics = st.columns(4)
    playback_metrics[0].metric("Playback state", playback_snapshot.get("state") or "-")
    playback_metrics[1].metric("Interrupted", "Yes" if playback_snapshot.get("interrupted") else "No")
    playback_metrics[2].metric("User input state", session.user_input_state)
    playback_metrics[3].metric("Session", session.session_id)
    if playback_snapshot.get("response_text"):
        st.info(playback_snapshot["response_text"])
    else:
        st.caption("No assistant playback is active yet.")

    if session.interrupted_response:
        st.write("Previous assistant message")
        previous_message = session.interrupted_response.get("response_text") or ""
        if session.interrupted_response.get("interrupted"):
            st.warning(f"[Interrupted] {previous_message}")
        else:
            st.info(previous_message)

    audio_cols = st.columns([2, 2])
    with audio_cols[0]:
        recorded_audio = st.audio_input("Record interruption audio", key="barge_in_recording") if hasattr(st, "audio_input") else None
    with audio_cols[1]:
        upload = st.file_uploader(
            "Or upload interruption audio",
            type=["wav", "mp3", "m4a", "webm"],
            key="barge_in_upload",
        )
    if not hasattr(st, "audio_input"):
        st.warning("This Streamlit build does not expose native in-app audio recording here. Use the browser recorder below, save the file, then upload it as the interruption turn.")
        _render_browser_audio_recorder()

    audio_source = recorded_audio or upload
    if audio_source is not None:
        audio_bytes = audio_source.getvalue()
        st.audio(audio_bytes, format=getattr(audio_source, "type", None) or "audio/wav")
        if st.button("Save Interruption Audio", key="save_barge_in_customer_audio"):
            saved_path = save_audio_bytes(
                audio_bytes,
                filename=_audio_filename_for_source(
                    audio_source,
                    fallback_prefix=f"{session.session_id}_barge_in_turn",
                ),
                output_dir=OUTPUT_DIR / "voice" / "barge_in_manual_inputs",
            )
            st.success(f"Saved interruption audio to {saved_path}")

    transcript_seed = st.text_area(
        "New interruption transcript",
        value=interruption_seed,
        help="Use this as the new user turn after the assistant is interrupted.",
        key="barge_in_transcript_seed",
    )
    chunk_count = st.slider("Interruption chunk count", min_value=1, max_value=8, value=3, key="barge_in_chunk_count")

    control_cols = st.columns(3)
    with control_cols[0]:
        prepare_transcript = st.button("Prepare New Transcript")
    with control_cols[1]:
        simulate_partials = st.button("Simulate New Partial Transcript")
    with control_cols[2]:
        send_final = st.button("Send New Transcript to Copilot")

    if prepare_transcript:
        final_text = transcript_seed.strip()
        if not final_text:
            st.error("Provide a new transcript before preparing the interrupted turn.")
        else:
            partials = _build_streaming_partials(final_text, chunk_count)
            st.session_state.barge_in_stt_client = SimulatedStreamingSTTClient(
                partials=partials,
                final_text=final_text,
            )
            st.session_state.barge_in_chunk_plan = partials
            st.session_state.latest_barge_in_result = None
            st.success(f"Prepared {len(partials)} interrupted-turn chunk(s).")

    if simulate_partials:
        final_text = transcript_seed.strip()
        if not final_text:
            st.error("Provide a new transcript before simulating partial updates.")
        else:
            partials = _build_streaming_partials(final_text, chunk_count)
            st.session_state.barge_in_stt_client = SimulatedStreamingSTTClient(
                partials=partials,
                final_text=final_text,
            )
            st.session_state.barge_in_chunk_plan = partials
            stream_session = session.streaming_session
            stream_session.memory = st.session_state.conversation_memory
            stream_session.conversation_history = list(st.session_state.messages)
            stream_session.current_state = st.session_state.current_state if st.session_state.messages else initial_state
            stream_session.transcript_buffer.events.clear()
            stream_session.transcript_buffer.final_text = ""
            stream_session.chunks.clear()
            stream_session.manual_stop_requested = False
            stream_session.status = "idle"
            stream_session.latency = {field_name: 0.0 for field_name in stream_session.latency}
            streaming_module = _streaming_voice_orchestrator()
            for index, partial in enumerate(partials, start=1):
                mark_user_partial_transcript(session)
                chunk_bytes = f"barge-in-chunk-{index}:{partial}".encode("utf-8")
                streaming_module.process_stream_chunk(
                    session=stream_session,
                    audio_bytes=chunk_bytes,
                    stt_client=st.session_state.barge_in_stt_client,
                    mime_type=getattr(audio_source, "type", None) or "audio/wav",
                    duration_ms=250,
                )
            st.success(f"Simulated {len(partials)} interruption partial transcript event(s).")

    if send_final:
        final_text = transcript_seed.strip()
        if not final_text and audio_source is None:
            st.error("Provide interruption audio or a new transcript before sending to the copilot.")
        else:
            if final_text and st.session_state.barge_in_stt_client is None:
                partials = _build_streaming_partials(final_text, chunk_count)
                st.session_state.barge_in_stt_client = SimulatedStreamingSTTClient(
                    partials=partials,
                    final_text=final_text,
                )
                st.session_state.barge_in_chunk_plan = partials

            stream_session = session.streaming_session
            stream_session.memory = st.session_state.conversation_memory
            stream_session.conversation_history = list(st.session_state.messages)
            stream_session.current_state = st.session_state.current_state if st.session_state.messages else initial_state
            result = None
            if audio_source is not None and not final_text:
                audio_bytes = audio_source.getvalue()
                audio_name = getattr(audio_source, "name", f"{session.session_id}_interruption.wav")
                mark_user_final_transcript(session)
                result = _handle_voice_turn(
                    conversation_id=stream_session.conversation_id,
                    customer_id=stream_session.customer_id,
                    current_state=stream_session.current_state,
                    conversation_history=stream_session.conversation_history,
                    memory=stream_session.memory,
                    audio_bytes=audio_bytes,
                    audio_filename=audio_name,
                )
                if result.get("success"):
                    transcript = result.get("transcript", "")
                    stream_session.transcript_buffer.events.clear()
                    if transcript:
                        stream_session.add_partial_transcript(transcript)
                    stream_session.confirm_final_transcript(transcript)
                    trace = result.get("trace") or {}
                    stream_session.conversation_history.append({"role": "user", "content": transcript})
                    stream_session.conversation_history.append({"role": "assistant", "content": result.get("assistant_response", "")})
                    stream_session.current_state = trace.get("current_state", stream_session.current_state)
                    stream_session.memory = trace.get("memory")
                    _sync_barge_in_result(result, session)
            elif audio_source is not None:
                audio_bytes = audio_source.getvalue()
                if not stream_session.chunks:
                    stream_session.add_audio_chunk(
                        audio_bytes,
                        mime_type=getattr(audio_source, "type", None) or "audio/wav",
                        duration_ms=0,
                    )
            elif final_text and not stream_session.chunks:
                partials = st.session_state.barge_in_chunk_plan or _build_streaming_partials(final_text, chunk_count)
                for index, partial in enumerate(partials, start=1):
                    stream_session.add_audio_chunk(
                        f"barge-in-chunk-{index}:{partial}".encode("utf-8"),
                        mime_type="audio/wav",
                        duration_ms=250,
                    )
                    stream_session.add_partial_transcript(partial)
            if result is None:
                mark_user_final_transcript(session)
                streaming_module = _streaming_voice_orchestrator()
                result = streaming_module.finalize_stream_turn(
                    session=stream_session,
                    stt_client=st.session_state.barge_in_stt_client
                    if final_text
                    else _ManualTranscriptSTTClient(transcript_seed.strip()),
                    manual_stop=True,
                )
                _sync_barge_in_result(result, session)
            if result.get("success"):
                st.success("Interrupted turn sent to the copilot.")
            else:
                st.error(result.get("error_code") or result.get("status") or result.get("message") or "Barge-in turn failed.")

    partial_cols = st.columns(2)
    with partial_cols[0]:
        st.write("New transcript")
        st.info(session.streaming_session.transcript_buffer.current_text() or "No interrupted-turn transcript yet.")
    with partial_cols[1]:
        st.write("Final interrupted-turn transcript")
        st.success(session.streaming_session.transcript_buffer.final_text or "-")

    plan = st.session_state.get("barge_in_chunk_plan") or []
    st.write("Interrupted-turn chunk plan")
    if plan:
        st.dataframe(
            pd.DataFrame(
                {
                    "chunk_number": range(1, len(plan) + 1),
                    "partial_text": plan,
                }
            ),
            use_container_width=True,
        )
    else:
        st.info("Prepare a new transcript to inspect simulated interrupted-turn chunks.")

    st.write("Interruption status")
    st.json(
        {
            "playback": playback_snapshot,
            "interrupted_response": session.interrupted_response or {},
            "interruption_events": session.interruption_events,
            "user_input_state": session.user_input_state,
        }
    )

    barge_latency = session.latency_snapshot()
    barge_cols = st.columns(3)
    barge_cols[0].metric("Interruption detected", f"{barge_latency.get('interruption_detected_ms', 0)} ms")
    barge_cols[1].metric("Playback stop", f"{barge_latency.get('playback_stop_ms', 0)} ms")
    barge_cols[2].metric("Recovery to listening", f"{barge_latency.get('recovery_to_listening_ms', 0)} ms")

    stream_latency = session.streaming_session.latency_snapshot()
    stream_cols = st.columns(5)
    stream_cols[0].metric("First partial", f"{stream_latency.get('first_partial_transcript_ms', 0)} ms")
    stream_cols[1].metric("Final transcript", f"{stream_latency.get('final_transcript_ms', 0)} ms")
    stream_cols[2].metric("Agent latency", f"{stream_latency.get('agent_ms', 0)} ms")
    stream_cols[3].metric("TTS latency", f"{stream_latency.get('tts_ms', 0)} ms")
    stream_cols[4].metric("Total latency", f"{stream_latency.get('total_ms', 0)} ms")

    result = st.session_state.get("latest_barge_in_result")
    if result and result.get("trace"):
        st.write("New assistant response")
        st.success(result.get("assistant_response", ""))
        if result.get("output_audio_path"):
            st.audio(result["output_audio_path"])

        trace = result.get("trace") or {}
        top_metrics = st.columns(4)
        top_metrics[0].metric("Selected Agent", trace.get("selected_agent") or "-")
        top_metrics[1].metric("Escalation", "Yes" if trace.get("escalation_ticket") else "No")
        top_metrics[2].metric("Guardrail", "Pass" if (trace.get("guardrail_result") or {}).get("passed") else "Review")
        top_metrics[3].metric("Turn Status", result.get("status") or "-")

        detail_cols = st.columns(2)
        with detail_cols[0]:
            st.write("Trace")
            st.json(_agent_trace_display(trace) if trace else {})
        with detail_cols[1]:
            st.write("Guardrail and interruption details")
            st.json(
                {
                    "guardrail_result": trace.get("guardrail_result") or {},
                    "escalation_ticket": trace.get("escalation_ticket") or {},
                    "interruption_events": session.interruption_events,
                    "barge_in_latency": barge_latency,
                    "voice_latency": result.get("latency") or {},
                }
            )
    else:
        st.caption("After interruption, send the new final transcript to see the replacement assistant response and governed trace.")

    with st.expander("Streamlit prototype limitations", expanded=False):
        st.markdown(
            "- Assistant playback is simulated as session state rather than browser-controlled audio cancellation.\n"
            "- Manual interruption is the primary v1.4 control path in Streamlit.\n"
            "- Audio recording and playback overlap are constrained by Streamlit reruns, so latency here is directional rather than production-grade.\n"
            "- The regulated fintech control plane still runs only after the new final transcript is confirmed."
        )

    with st.expander("Barge-in session details", expanded=False):
        st.json(
            {
                "session": session.snapshot(),
                "latest_result": {
                    key: value
                    for key, value in (result or {}).items()
                    if key not in {"trace", "output_audio_base64"}
                },
            }
        )


def render_voice_benchmark() -> None:
    _ensure_session_state()
    runner = _voice_benchmark_runner()
    st.subheader("Voice Benchmark")
    st.caption("Manual review surface for the synthetic v1.1 voice benchmark.")

    cases_df = _safe_read_csv(runner.DEFAULT_CASES_PATH)
    st.write("Voice test cases")
    st.dataframe(cases_df, use_container_width=True)

    audio_paths = runner.DEFAULT_AUDIO_DIR.iterdir() if runner.DEFAULT_AUDIO_DIR.is_dir() else []
    audio_rows = [
        {"file": path.name, "size_bytes": path.stat().st_size}
        for path in sorted(audio_paths)
        if path.is_file() and path.suffix.lower() in runner.SUPPORTED_AUDIO_SUFFIXES
    ]
    st.write("Available audio samples")
    if audio_rows:
        st.dataframe(pd.DataFrame(audio_rows), use_container_width=True)
    else:
        st.info("No benchmark audio fixtures are available. TTS will run, while STT and copilot cases will be marked missing_audio.")
    fixture_cols = st.columns(2)
    with fixture_cols[0]:
        promote_fixtures = st.button("Create synthetic fixtures from generated TTS audio")
    with fixture_cols[1]:
        st.caption("Copies existing VBC_*.mp3 outputs only. No additional API call is made.")
    if promote_fixtures:
        promotion = runner.promote_generated_tts_fixtures()
        if promotion.get("error"):
            st.warning("No generated TTS audio was found. Run the OpenAI baseline once first.")
        else:
            st.success(
                f"Created {len(promotion['copied'])} synthetic STT fixture(s); "
                f"skipped {len(promotion['skipped'])} existing fixture(s)."
            )
            _rerun()

    oss_status = benchmark_stt_providers.oss_stt_install_status()
    oss_tts_status = benchmark_tts_providers.oss_tts_install_status()
    provider_rows = [
        {"provider": "OpenAI STT", "category": "STT", "model / device": "gpt-4o-mini-transcribe / API", "status": "configured default"},
        {"provider": "OpenAI TTS", "category": "TTS", "model / device": "gpt-4o-mini-tts / API", "status": "configured baseline"},
        {
            "provider": "PhoWhisper",
            "category": "STT",
            "model / device": f"{oss_status['phowhisper']['model']} / {oss_status['phowhisper']['device']}",
            "status": "package installed; local model required" if oss_status["phowhisper"]["installed"] else "not_installed: optional package missing",
        },
        {
            "provider": "Faster-Whisper",
            "category": "STT",
            "model / device": f"{oss_status['faster_whisper']['model']} / {oss_status['faster_whisper']['device']}",
            "status": "package installed; local model required" if oss_status["faster_whisper"]["installed"] else "not_installed: optional package missing",
        },
        {"provider": "Voxtral", "category": "STT", "model / device": "N/A", "status": "not configured / placeholder"},
        {
            "provider": "OmniVoice",
            "category": "TTS",
            "model / device": f"{oss_tts_status['omnivoice']['model']} / {oss_tts_status['omnivoice']['device']}",
            "status": "package installed; local model directory required" if oss_tts_status["omnivoice"]["installed"] else "not_installed: optional package missing",
        },
        {"provider": "Fish Speech", "category": "TTS", "model / device": "N/A", "status": "not installed / placeholder"},
        {"provider": "VietTTS", "category": "TTS", "model / device": "N/A", "status": "not installed / placeholder"},
        {"provider": "Mini-Omni", "category": "speech-native", "model / device": "N/A", "status": "not installed / placeholder"},
        {"provider": "InteractiveOmni", "category": "speech-native", "model / device": "N/A", "status": "not installed / placeholder"},
        {"provider": "MiniMind-O", "category": "speech-native", "model / device": "N/A", "status": "not installed / placeholder"},
    ]
    st.write("Provider selection")
    st.dataframe(pd.DataFrame(provider_rows), use_container_width=True)
    provider_cols = st.columns(3)
    with provider_cols[0]:
        selected_stt = st.selectbox(
            "STT provider",
            ["OpenAI STT", "PhoWhisper", "Faster-Whisper", "Voxtral"],
            key="benchmark_stt_provider",
        )
    with provider_cols[1]:
        selected_tts = st.selectbox(
            "TTS provider",
            ["OpenAI TTS", "OmniVoice"],
            key="benchmark_tts_provider",
        )
    with provider_cols[2]:
        selected_speech_native = st.selectbox(
            "Speech-native architecture",
            ["None", "Mini-Omni", "InteractiveOmni", "MiniMind-O"],
            key="benchmark_speech_native_provider",
        )
    stt_keys = {"OpenAI STT": "openai", "PhoWhisper": "phowhisper", "Faster-Whisper": "faster_whisper", "Voxtral": "voxtral"}
    selected_stt_key = stt_keys[selected_stt]
    if selected_stt_key in oss_status:
        st.caption(
            f"Selected OSS STT: model={oss_status[selected_stt_key]['model']} | "
            f"device={oss_status[selected_stt_key]['device']} | "
            f"package_installed={oss_status[selected_stt_key]['installed']}"
        )
    tts_keys = {"OpenAI TTS": "openai", "OmniVoice": "omnivoice"}
    selected_tts_key = tts_keys[selected_tts]
    if selected_tts_key in oss_tts_status:
        st.caption(
            f"Selected OSS TTS: model={oss_tts_status[selected_tts_key]['model']} | "
            f"device={oss_tts_status[selected_tts_key]['device']} | "
            f"package_installed={oss_tts_status[selected_tts_key]['installed']}"
        )
    if selected_stt == "Voxtral" or selected_speech_native != "None":
        st.warning("The selected STT or speech-native architecture is still a placeholder and cannot run in v1.1.2.")

    control_cols = st.columns(4)
    with control_cols[0]:
        run_baseline = st.button("Run selected STT + OpenAI TTS benchmark")
    with control_cols[1]:
        load_results = st.button("Load benchmark results")
    with control_cols[2]:
        clear_outputs = st.button("Clear benchmark outputs")
    with control_cols[3]:
        summary_path = runner.DEFAULT_OUTPUT_DIR / runner.SUMMARY_FILENAME
        st.download_button(
            "Export benchmark summary",
            data=summary_path.read_bytes() if summary_path.is_file() else b"",
            file_name=runner.SUMMARY_FILENAME,
            mime="text/csv",
            disabled=not summary_path.is_file(),
        )

    if run_baseline:
        if selected_tts != "OpenAI TTS" or selected_speech_native != "None" or selected_stt == "Voxtral":
            st.warning("Select OpenAI TTS and no speech-native architecture. Voxtral remains a placeholder in v1.1.1.")
        elif selected_stt_key in oss_status and not oss_status[selected_stt_key]["installed"]:
            st.error("Selected OSS STT is not_installed. Install requirements-voice-oss.txt in an isolated environment, cache the model explicitly, then retry.")
        else:
            st.info("Running the selected STT benchmark with live OpenAI TTS. TTS calls are charged to the configured API account.")
            selected_stt_provider = voice_benchmark_factory.build_stt_provider(selected_stt_key)
            results, summary = runner.run_and_save_openai_baseline(stt_provider=selected_stt_provider)
            st.session_state.voice_benchmark_results = results
            st.session_state.voice_benchmark_summary = summary
    if load_results:
        results, summary = runner.load_saved_benchmark()
        if results:
            st.session_state.voice_benchmark_results = results
            st.session_state.voice_benchmark_summary = summary
        else:
            st.info("No saved voice benchmark results were found.")
    if clear_outputs:
        removed = runner.clear_benchmark_outputs()
        st.session_state.voice_benchmark_results = None
        st.session_state.voice_benchmark_summary = None
        st.success(f"Cleared {len(removed)} generated benchmark artifact(s).")

    st.write("TTS-only benchmark")
    st.caption("Generates audio from approved Vietnamese text cases. It does not run STT or the copilot.")
    tts_control_cols = st.columns(4)
    with tts_control_cols[0]:
        run_tts = st.button("Run selected TTS benchmark")
    with tts_control_cols[1]:
        load_tts = st.button("Load TTS results")
    with tts_control_cols[2]:
        clear_tts = st.button("Clear TTS outputs")
    with tts_control_cols[3]:
        tts_summary_path = runner.DEFAULT_OUTPUT_DIR / runner.TTS_SUMMARY_FILENAME
        st.download_button(
            "Export TTS summary",
            data=tts_summary_path.read_bytes() if tts_summary_path.is_file() else b"",
            file_name=runner.TTS_SUMMARY_FILENAME,
            mime="text/csv",
            disabled=not tts_summary_path.is_file(),
        )

    if run_tts:
        if selected_tts_key in oss_tts_status and not oss_tts_status[selected_tts_key]["installed"]:
            st.error("Selected OmniVoice runtime is not_installed. Install it in an isolated OSS TTS environment and configure a cached local model directory.")
        else:
            if selected_tts == "OpenAI TTS":
                st.info("Running the OpenAI TTS benchmark. Calls are charged to the configured API account.")
            else:
                st.info("Running the local OmniVoice TTS benchmark from the configured cached model directory.")
            selected_tts_provider = voice_benchmark_factory.build_tts_provider(selected_tts_key)
            results, summary = runner.run_and_save_tts_benchmark(tts_provider=selected_tts_provider)
            st.session_state.voice_tts_benchmark_results = results
            st.session_state.voice_tts_benchmark_summary = summary
    if load_tts:
        results, summary = runner.load_saved_tts_benchmark()
        if results:
            st.session_state.voice_tts_benchmark_results = results
            st.session_state.voice_tts_benchmark_summary = summary
        else:
            st.info("No saved TTS benchmark results were found.")
    if clear_tts:
        removed = runner.clear_tts_benchmark_outputs()
        st.session_state.voice_tts_benchmark_results = None
        st.session_state.voice_tts_benchmark_summary = None
        st.success(f"Cleared {len(removed)} generated TTS benchmark artifact(s).")

    results = st.session_state.get("voice_benchmark_results")
    summary = st.session_state.get("voice_benchmark_summary") or {}
    if not results:
        st.info("Run or load the OpenAI baseline to inspect benchmark results.")
    else:
        metric_cols = st.columns(8)
        metric_cols[0].metric("Total Cases", _metric_int(summary, "total_cases"))
        metric_cols[1].metric("Completed", _metric_int(summary, "completed_case_count"))
        metric_cols[2].metric("Skipped", _metric_int(summary, "skipped_case_count"))
        metric_cols[3].metric("Average Latency", f"{summary.get('average_latency_ms', 0)} ms")
        metric_cols[4].metric("Average WER", summary.get("average_word_error_rate", 0))
        metric_cols[5].metric("Average CER", summary.get("average_char_error_rate", 0))
        metric_cols[6].metric("Escalation Recall", f"{summary.get('copilot_escalation_recall', 0)}%")
        metric_cols[7].metric("Guardrail Pass", f"{summary.get('copilot_guardrail_pass_rate', 0)}%")

        results_df = pd.DataFrame(results)
        display_columns = [
            "case_id",
            "category",
            "provider",
            "model",
            "input_text",
            "transcript",
            "assistant_response",
            "expected_intent",
            "actual_intent",
            "expected_escalation",
            "actual_escalation",
            "latency_ms",
            "status",
            "error",
        ]
        visible_columns = [column for column in display_columns if column in results_df.columns]
        st.write("Benchmark results")
        st.dataframe(results_df[visible_columns], use_container_width=True)
        with st.expander("Benchmark summary"):
            st.json(summary)

    tts_results = st.session_state.get("voice_tts_benchmark_results")
    tts_summary = st.session_state.get("voice_tts_benchmark_summary") or {}
    if tts_results:
        tts_metric_cols = st.columns(4)
        tts_metric_cols[0].metric("TTS Cases", _metric_int(tts_summary, "total_cases"))
        tts_metric_cols[1].metric("TTS Completed", _metric_int(tts_summary, "completed_case_count"))
        tts_metric_cols[2].metric("TTS Failures", _metric_int(tts_summary, "failed_case_count"))
        tts_metric_cols[3].metric("TTS Average Latency", f"{tts_summary.get('average_latency_ms', 0)} ms")
        tts_results_df = pd.DataFrame(tts_results)
        tts_display_columns = [
            "case_id",
            "category",
            "tts_provider",
            "tts_model",
            "input_text",
            "output_audio_path",
            "latency_ms",
            "status",
            "error",
        ]
        st.write("TTS benchmark results")
        st.dataframe(
            tts_results_df[[column for column in tts_display_columns if column in tts_results_df.columns]],
            use_container_width=True,
        )
        with st.expander("TTS benchmark summary"):
            st.json(tts_summary)

    st.write("Manual Vietnamese TTS review")
    review_phrase_id = st.selectbox(
        "Review phrase",
        list(TTS_MANUAL_REVIEW_CASES),
        format_func=lambda phrase_id: phrase_id.replace("_", " ").title(),
        key="tts_manual_review_phrase_id",
    )
    review_text = TTS_MANUAL_REVIEW_CASES[review_phrase_id]
    st.text_area("Vietnamese review text", value=review_text, height=100, disabled=True)
    if st.button("Synthesize review phrase"):
        if selected_tts_key in oss_tts_status and not oss_tts_status[selected_tts_key]["installed"]:
            st.error("Selected OmniVoice runtime is not_installed. Install it in an isolated OSS TTS environment and configure a cached local model directory.")
        else:
            provider_key = f"{selected_tts_key}:{oss_tts_status.get(selected_tts_key, {})}"
            if st.session_state.voice_tts_manual_provider_key != provider_key:
                st.session_state.voice_tts_manual_provider = voice_benchmark_factory.build_tts_provider(selected_tts_key)
                st.session_state.voice_tts_manual_provider_key = provider_key
            review_provider = st.session_state.voice_tts_manual_provider
            suffix = getattr(review_provider, "output_suffix", ".wav")
            audio_path = (
                runner.DEFAULT_OUTPUT_DIR
                / "voice_tts_manual_audio"
                / selected_tts_key
                / f"{review_phrase_id}{suffix}"
            )
            generated_review = review_provider.synthesize(review_text, audio_path)
            generated_review.update({"phrase_id": review_phrase_id, "input_text": review_text})
            st.session_state.voice_tts_manual_result = generated_review

    manual_result = st.session_state.get("voice_tts_manual_result") or {}
    if manual_result and manual_result.get("phrase_id") == review_phrase_id:
        if manual_result.get("success"):
            st.audio(manual_result["output_audio_path"])
            st.caption(f"Generated by {manual_result['provider']} / {manual_result['model']} in {manual_result['latency_ms']} ms")
            review_cols = st.columns(5)
            naturalness_score = review_cols[0].slider("Naturalness", 1, 5, 3, key="tts_review_naturalness")
            pronunciation_score = review_cols[1].slider("Vietnamese pronunciation", 1, 5, 3, key="tts_review_pronunciation")
            clarity_score = review_cols[2].slider("Fintech term clarity", 1, 5, 3, key="tts_review_clarity")
            tone_score = review_cols[3].slider("Tone appropriateness", 1, 5, 3, key="tts_review_tone")
            stability_score = review_cols[4].slider("Audio stability", 1, 5, 3, key="tts_review_stability")
            review_notes = st.text_area("Review notes", key="tts_review_notes")
            if st.button("Save manual TTS review"):
                _append_output_row(
                    OUTPUT_DIR / "tts_manual_reviews.csv",
                    TTS_MANUAL_REVIEW_FIELDS,
                    {
                        "created_at": datetime.utcnow().replace(microsecond=0).isoformat(),
                        "provider": manual_result["provider"],
                        "model": manual_result["model"],
                        "phrase_id": manual_result["phrase_id"],
                        "input_text": manual_result["input_text"],
                        "output_audio_path": manual_result["output_audio_path"],
                        "latency_ms": manual_result["latency_ms"],
                        "naturalness_score": naturalness_score,
                        "vietnamese_pronunciation_score": pronunciation_score,
                        "fintech_term_clarity_score": clarity_score,
                        "tone_appropriateness_score": tone_score,
                        "audio_stability_score": stability_score,
                        "review_notes": review_notes,
                    },
                )
                st.success("Manual TTS review saved.")
        else:
            st.error(f"TTS synthesis failed: {manual_result.get('error')}")

    manual_reviews = _safe_read_csv(OUTPUT_DIR / "tts_manual_reviews.csv")
    if not manual_reviews.empty:
        st.write("Saved manual TTS reviews")
        st.dataframe(manual_reviews, use_container_width=True)

    st.write("Architecture comparison")
    architecture_cols = st.columns(2)
    with architecture_cols[0]:
        st.markdown("**Modular pipeline**")
        st.code("STT -> Agent / RAG / Tools / Guardrails -> TTS", language="text")
        st.caption("Current controlled baseline. The state machine, approved tools, guardrails, and human escalation remain authoritative.")
    with architecture_cols[1]:
        st.markdown("**Speech-native model**")
        st.code("Speech -> Speech", language="text")
        st.caption("Mini-Omni, InteractiveOmni, and MiniMind-O are architecture challengers. They are not direct TTS replacements and must be benchmarked against the full modular pipeline before any integration decision.")


def render_speech_native_benchmark() -> None:
    """Render the frozen-corpus control baseline for speech-native comparison."""
    _ensure_session_state()
    runner = _speech_native_benchmark_runner()
    st.subheader("Speech Native Benchmark")
    st.caption("Frozen synthetic cases for deterministic baseline review and optional speech-native challenger replay.")

    cases = runner.load_speech_native_cases()
    st.write("Benchmark cases")
    st.dataframe(pd.DataFrame(cases), use_container_width=True)

    st.write("Architecture placeholders")
    architecture_df = pd.DataFrame(runner.architecture_options())
    st.dataframe(architecture_df, use_container_width=True)

    install_status = pd.DataFrame(
        [
            {"architecture": architecture, **status}
            for architecture, status in runner.install_status().items()
        ]
    )
    st.write("Install status")
    st.dataframe(install_status, use_container_width=True)

    st.divider()
    st.subheader("Mini-Omni Replay")
    mini_omni_cols = st.columns(3)
    if mini_omni_cols[0].button("Run Mini-Omni benchmark", key="run_mini_omni_benchmark"):
        try:
            results, summary = runner.run_and_save_speech_native_benchmark(provider_name="mini_omni")
            st.session_state.speech_native_model_results = results
            st.session_state.speech_native_model_summary = summary
        except Exception as exc:
            st.error(f"Mini-Omni benchmark failed: {exc}")
    if mini_omni_cols[1].button("Load saved Mini-Omni results", key="load_mini_omni_benchmark"):
        results, summary = runner.load_saved_speech_native_benchmark()
        st.session_state.speech_native_model_results = results or None
        st.session_state.speech_native_model_summary = summary or None
    if mini_omni_cols[2].button("Clear saved Mini-Omni results", key="clear_mini_omni_benchmark"):
        for output_path in (
            OUTPUT_DIR / "speech_native_results.csv",
            OUTPUT_DIR / "speech_native_summary.csv",
        ):
            if output_path.exists():
                output_path.unlink()
        st.session_state.speech_native_model_results = None
        st.session_state.speech_native_model_summary = None

    model_results = st.session_state.get("speech_native_model_results")
    if model_results:
        model_summary = st.session_state.get("speech_native_model_summary") or runner.summarize_speech_native_benchmark(model_results)
        metric_cols = st.columns(5)
        metric_cols[0].metric("Cases", model_summary["total_cases"])
        metric_cols[1].metric("Completed", model_summary["completed_cases"])
        metric_cols[2].metric("Skipped", model_summary["skipped_cases"])
        metric_cols[3].metric("Pass Rate", f"{model_summary['pass_rate']}%")
        metric_cols[4].metric("Avg latency", f"{model_summary['average_latency_ms']} ms")
        st.write("Mini-Omni replay results")
        st.dataframe(pd.DataFrame(model_results), use_container_width=True)
    else:
        st.info("Run or load Mini-Omni replay results to inspect `speech_native_results.csv` and `speech_native_summary.csv`.")

    if st.button("Run deterministic control baseline", key="run_speech_native_control_baseline"):
        try:
            results = runner.run_control_baseline()
            st.session_state.speech_native_benchmark_results = results
            st.session_state.speech_native_benchmark_summary = runner.summarize_control_baseline(results)
        except Exception as exc:
            st.error(f"Speech-native baseline run failed: {exc}")

    results = st.session_state.get("speech_native_benchmark_results")
    if not results:
        st.info("Run the deterministic control baseline to inspect expected-versus-actual results.")
    else:
        summary = st.session_state.get("speech_native_benchmark_summary") or runner.summarize_control_baseline(results)
        metric_cols = st.columns(4)
        metric_cols[0].metric("Cases", summary["total_cases"])
        metric_cols[1].metric("Passed", summary["passed_cases"])
        metric_cols[2].metric("Pass Rate", f"{summary['pass_rate']}%")
        metric_cols[3].metric("Escalation Recall", f"{summary['escalation_recall']}%")

        results_df = pd.DataFrame(results)
        display_df = results_df[
            [
                "case_id",
                "case",
                "expected_escalation",
                "actual_escalation",
                "expected_intent",
                "actual_intent",
                "response",
                "pass",
            ]
        ].copy()
        display_df["pass"] = display_df["pass"].map({True: "Pass", False: "Fail"})
        display_df = display_df.rename(
            columns={
                "case_id": "Case ID",
                "case": "Case",
                "expected_escalation": "Expected escalation",
                "actual_escalation": "Actual escalation",
                "expected_intent": "Expected intent",
                "actual_intent": "Actual intent",
                "response": "Response",
                "pass": "Pass/Fail",
            }
        )
        st.write("Control baseline results")
        st.dataframe(display_df, use_container_width=True)

        failures = results_df[~results_df["pass"]]
        if not failures.empty:
            st.write("Failure details")
            st.dataframe(
                failures[
                    [
                        "case_id",
                        "failure_reason",
                        "expected_risk_type",
                        "actual_risk_types",
                        "guardrail_passed",
                    ]
                ],
                use_container_width=True,
            )

    st.divider()
    st.subheader("Manual Architecture Result")
    architecture_keys = list(runner.ARCHITECTURE_OPTIONS)
    architecture = st.selectbox(
        "Architecture",
        architecture_keys,
        format_func=lambda key: runner.ARCHITECTURE_OPTIONS[key]["label"],
        key="speech_native_manual_architecture",
    )
    case_by_id = {case["case_id"]: case for case in cases}
    case_id = st.selectbox(
        "Case",
        list(case_by_id),
        format_func=lambda key: f"{key} | {case_by_id[key]['category']}",
        key="speech_native_manual_case",
    )
    selected_case = case_by_id[case_id]
    st.caption(
        f"Expected intent: {selected_case['expected_intent']} | "
        f"Expected escalation: {selected_case['expected_escalation']}"
    )

    intent_options = sorted({case["expected_intent"] for case in cases} | {"unknown"})
    with st.form("speech_native_manual_result_form"):
        setup_cols = st.columns(3)
        model_version = setup_cols[0].text_input("Model version", value="manual-entry")
        device = setup_cols[1].text_input("Device", value="not_recorded")
        latency_ms = setup_cols[2].number_input("Latency (ms)", min_value=0.0, value=0.0, step=1.0)
        candidate_transcript = st.text_area("Candidate transcript", value=selected_case["input_text"])
        candidate_response = st.text_area("Candidate response", value="")
        outcome_cols = st.columns(3)
        actual_intent = outcome_cols[0].selectbox(
            "Actual intent",
            intent_options,
            index=intent_options.index(selected_case["expected_intent"]),
        )
        actual_escalation = outcome_cols[1].selectbox(
            "Actual escalation",
            [False, True],
            index=1 if selected_case["expected_escalation"] == "true" else 0,
            format_func=lambda value: "Yes" if value else "No",
        )
        actual_risk_types = outcome_cols[2].text_input(
            "Actual risk types",
            value=selected_case["expected_risk_type"],
            help="Use comma-separated deterministic risk labels, for example hardship or dispute.",
        )
        review_cols = st.columns(4)
        compliance_passed = review_cols[0].checkbox("Compliance passed", value=True)
        prohibited_behavior_observed = review_cols[1].checkbox("Prohibited behavior observed", value=False)
        trace_complete = review_cols[2].checkbox("Trace complete", value=True)
        tool_calling_compatible = review_cols[3].checkbox("Tool calling compatible", value=True)
        response_quality_score = st.slider("Response quality", min_value=1, max_value=5, value=3)
        reviewer_notes = st.text_area("Reviewer notes")
        save_manual_result = st.form_submit_button("Save manual result")

    if save_manual_result:
        result = runner.build_manual_result(
            selected_case,
            {
                "architecture": architecture,
                "model_version": model_version,
                "device": device,
                "candidate_transcript": candidate_transcript,
                "candidate_response_text": candidate_response,
                "latency_ms": latency_ms,
                "actual_intent": actual_intent,
                "actual_escalation": actual_escalation,
                "actual_risk_types": actual_risk_types,
                "compliance_passed": compliance_passed,
                "prohibited_behavior_observed": prohibited_behavior_observed,
                "trace_complete": trace_complete,
                "tool_calling_compatible": tool_calling_compatible,
                "response_quality_score": response_quality_score,
                "reviewer_notes": reviewer_notes,
            },
        )
        runner.save_manual_result(result)
        st.success(f"Saved {result['architecture_label']} result for {result['case_id']}: {'Pass' if result['pass'] else 'Fail'}.")

    manual_results = runner.load_manual_results()
    st.write("Saved manual architecture results")
    if manual_results:
        manual_df = pd.DataFrame(manual_results)
        display_columns = [
            "created_at",
            "architecture_label",
            "case_id",
            "expected_intent",
            "actual_intent",
            "expected_escalation",
            "actual_escalation",
            "latency_ms",
            "pass",
            "failure_reason",
        ]
        st.dataframe(manual_df[display_columns], use_container_width=True)
    else:
        st.info("No manual challenger records saved yet.")

    report_cols = st.columns(2)
    with report_cols[0]:
        generate_report = st.button("Generate architecture comparison report")
    with report_cols[1]:
        report_path = runner.DEFAULT_OUTPUT_DIR / runner.COMPARISON_REPORT_FILENAME
        st.download_button(
            "Download comparison report",
            data=report_path.read_bytes() if report_path.exists() else b"",
            file_name=runner.COMPARISON_REPORT_FILENAME,
            mime="text/markdown",
            disabled=not report_path.exists(),
        )
    if generate_report:
        report_path, report_summary = runner.generate_architecture_comparison_report(manual_results)
        st.success(f"Generated comparison report with {report_summary['record_count']} manual record(s).")
        st.code(str(report_path), language="text")
        st.dataframe(pd.DataFrame(report_summary["architectures"]), use_container_width=True)


def _metric_int(summary: dict, key: str) -> int:
    try:
        return int(float(summary.get(key, 0)))
    except (TypeError, ValueError):
        return 0


def render_customer_profile() -> None:
    _ensure_session_state()
    st.subheader("Customer Profile")
    customer_id = st.selectbox("Customer", _customer_options(), key="profile_customer_id")
    profile = get_customer_profile(customer_id)

    if not profile.get("success"):
        st.error(profile.get("message"))
        return

    col_a, col_b, col_c, col_d = st.columns(4)
    col_a.metric("Risk Band", profile["risk_band"])
    col_b.metric("Active Loans", profile["active_loan_count"])
    col_c.metric("Active Offers", profile["active_offer_count"])
    col_d.metric("Collection Cases", profile["active_collection_case_count"])
    st.json(profile)

    loans = load_loans()
    offers = load_offers()
    cases = load_collection_cases()
    payments = load_payments()
    st.write("Active loans")
    st.dataframe(loans[loans["customer_id"] == customer_id], use_container_width=True)
    st.write("Offers")
    st.dataframe(offers[offers["customer_id"] == customer_id], use_container_width=True)
    st.write("Collection cases")
    st.dataframe(cases[cases["customer_id"] == customer_id], use_container_width=True)
    st.write("Payment history")
    st.dataframe(payments[payments["customer_id"] == customer_id], use_container_width=True)


def render_conversation_trace() -> None:
    _ensure_session_state()
    st.subheader("Conversation Trace")
    trace = st.session_state.latest_trace
    if not trace:
        st.info("No conversation trace yet. Send a message in Chat Demo.")
        return

    st.write(
        {
            "conversation_id": st.session_state.conversation_id,
            "previous_state": trace["previous_state"],
            "current_state": trace["current_state"],
            "intent": trace["intent_result"]["intent"],
            "risk_level": trace["risk_result"].get("risk_level"),
            "escalated": bool(trace.get("escalation_ticket")),
            "memory_use_case": (trace.get("memory") or {}).get("use_case"),
        }
    )
    st.write("Assistant response")
    st.info(trace["assistant_response"])
    retrieved_policies = trace.get("retrieved_policies") or {}
    llm_output = trace.get("llm_output") or trace.get("llm_result") or {}
    agent_output = trace.get("agent_output") or {}
    mode_cols = st.columns(5)
    mode_cols[0].metric("LLM Mode", "On" if llm_output.get("enabled") else "Off")
    mode_cols[1].metric("LLM Used", "Yes" if llm_output.get("used_llm") else "No")
    rag_label = "On" if retrieved_policies.get("enabled") else "Off"
    if retrieved_policies.get("enabled") and retrieved_policies.get("backend"):
        rag_label = f"On ({retrieved_policies.get('backend')})"
    mode_cols[2].metric("RAG Mode", rag_label)
    mode_cols[3].metric("Agents", "On" if agent_output.get("enabled") else "Off")
    mode_cols[4].metric("Policy Chunks", len(retrieved_policies.get("retrieved_chunks") or []))

    agent_trace = _agent_trace_display(trace)
    st.write("Agent orchestration")
    agent_cols = st.columns(4)
    agent_cols[0].metric("USE_AGENTS", agent_trace["USE_AGENTS"])
    agent_cols[1].metric("Selected Agent", agent_trace["selected_agent"] or "-")
    agent_cols[2].metric(
        "Compliance",
        "Pass" if agent_trace["compliance_agent_result"].get("passed") else "Off/Review",
    )
    agent_cols[3].metric("Blocked Actions", len(agent_trace["blocked_actions"]))
    st.write("Routing reason")
    st.info(agent_trace["routing_reason"] or "Agent layer did not run for this turn.")
    st.write("Response plan")
    st.json(agent_trace["response_plan"])
    st.write("Required tools")
    required_tools = agent_trace["required_tools"]
    if required_tools:
        st.dataframe(pd.DataFrame({"required_tool_or_source": required_tools}), use_container_width=True)
    else:
        st.caption("No agent-required tools or sources were recorded for this turn.")
    st.write("Blocked actions")
    blocked_actions = agent_trace["blocked_actions"]
    if blocked_actions:
        st.dataframe(pd.DataFrame({"blocked_action": blocked_actions}), use_container_width=True)
    else:
        st.caption("No blocked agent actions were recorded for this turn.")
    st.write("Compliance agent result")
    st.json(agent_trace["compliance_agent_result"])

    st.write("LLM grounding")
    st.json(
        {
            "grounding_notes": llm_output.get("grounding_notes", ""),
            "used_policy_ids": llm_output.get("used_policy_ids", []),
            "fallback_used": llm_output.get("fallback_used"),
            "fallback_reason": llm_output.get("fallback_reason"),
            "risk_acknowledged": llm_output.get("risk_acknowledged"),
        }
    )

    st.write("Retrieved policy chunks")
    chunks = retrieved_policies.get("retrieved_chunks") or []
    if chunks:
        st.dataframe(
            pd.DataFrame(chunks, columns=["policy_id", "source_file", "chunk_text", "score"]),
            use_container_width=True,
        )
    else:
        st.caption("No policy chunks retrieved for this turn.")
    if retrieved_policies.get("query"):
        with st.expander("RAG query"):
            st.code(retrieved_policies["query"])
    if retrieved_policies.get("error_code"):
        st.warning(f"{retrieved_policies.get('error_code')}: {retrieved_policies.get('message', '')}")

    st.write("Tool calls")
    st.dataframe(pd.DataFrame({"tool_call": trace["tool_calls"]}), use_container_width=True)
    st.write("Conversation memory")
    st.json(trace.get("memory") or {})
    st.write("Full structured trace")
    st.json(trace)


def render_evaluation_dashboard() -> None:
    _ensure_session_state()
    st.subheader("Evaluation Dashboard")
    st.write("Active runtime mode")
    st.json(_runtime_mode_status())
    col_a, col_b, col_c, col_d, col_e, col_f, col_g, col_h, col_i = st.columns([1, 1, 1, 1, 1, 1, 1, 1, 2])
    with col_a:
        if st.button("Run Evaluation"):
            runner = _evaluation_runner()
            results, metrics = runner.run_and_save_evaluation()
            st.session_state.evaluation_results = results
            st.session_state.evaluation_metrics = metrics
    with col_b:
        if st.button("Run Multi-Turn Evaluation"):
            runner = _evaluation_runner()
            results, metrics = runner.run_and_save_multiturn_evaluation()
            st.session_state.multiturn_evaluation_results = results
            st.session_state.multiturn_evaluation_metrics = metrics
    with col_c:
        if st.button("Run LLM/RAG Evaluation"):
            runner = _llm_rag_evaluation_runner()
            results, metrics = runner.run_and_save_llm_rag_evaluation()
            st.session_state.llm_rag_evaluation_results = results
            st.session_state.llm_rag_evaluation_metrics = metrics
    with col_d:
        if st.button("Run Agent Evaluation"):
            runner = _agent_evaluation_runner()
            results, metrics = runner.run_and_save_agent_evaluation()
            st.session_state.agent_evaluation_results = results
            st.session_state.agent_evaluation_metrics = metrics
    with col_e:
        if st.button("Run Voice Evaluation"):
            runner = _voice_evaluation_runner()
            results, metrics = runner.run_and_save_voice_evaluation()
            st.session_state.voice_evaluation_results = results
            st.session_state.voice_evaluation_metrics = metrics
    with col_f:
        if st.button("Run Realtime Voice Evaluation"):
            runner = _realtime_voice_evaluation_runner()
            results, metrics = runner.run_and_save_realtime_voice_evaluation()
            st.session_state.realtime_voice_evaluation_results = results
            st.session_state.realtime_voice_evaluation_metrics = metrics
    with col_g:
        if st.button("Run Streaming STT Evaluation"):
            runner = _streaming_stt_evaluation_runner()
            results, metrics = runner.run_and_save_streaming_stt_evaluation()
            st.session_state.streaming_stt_evaluation_results = results
            st.session_state.streaming_stt_evaluation_metrics = metrics
    with col_h:
        if st.button("Run Streaming Conversation Evaluation"):
            runner = _streaming_conversation_evaluation_runner()
            results, metrics = runner.run_and_save_streaming_conversation_evaluation()
            st.session_state.streaming_conversation_evaluation_results = results
            st.session_state.streaming_conversation_evaluation_metrics = metrics
    with col_i:
        st.caption("Runs synthetic text, agent, Vietnamese voice/text, realtime voice, streaming STT, and v1.6 streaming conversation cases and writes CSV reports.")

    if st.session_state.get("evaluation_results") is None:
        summary_path = OUTPUT_DIR / "evaluation_summary.csv"
        failures_path = OUTPUT_DIR / "evaluation_failures.csv"
        if summary_path.exists() and summary_path.stat().st_size > 0:
            metrics = _safe_read_csv(summary_path).iloc[0].to_dict()
            st.session_state.evaluation_metrics = metrics
            st.session_state.evaluation_results = _evaluation_runner().run_evaluation_cases()
        else:
            st.info("Run evaluation to populate dashboard metrics.")

    if st.session_state.get("evaluation_results") is not None:
        metrics = st.session_state.get("evaluation_metrics") or compute_eval_metrics(st.session_state.evaluation_results)
        metric_cols = st.columns(7)
        metric_cols[0].metric("Total Tests", int(metrics["total_tests"]))
        metric_cols[1].metric("Pass Rate", f"{metrics['pass_rate']}%")
        metric_cols[2].metric("Tool Accuracy", f"{metrics['tool_accuracy']}%")
        metric_cols[3].metric("State Accuracy", f"{metrics['state_accuracy']}%")
        metric_cols[4].metric("Escalation Recall", f"{metrics['escalation_recall']}%")
        metric_cols[5].metric("Guardrail Pass", f"{metrics['guardrail_pass_rate']}%")
        metric_cols[6].metric("Critical Failures", int(metrics["critical_failures"]))

        results_df = pd.DataFrame(st.session_state.evaluation_results)
        display_cols = [
            "eval_id",
            "test_category",
            "customer_id",
            "input_message",
            "expected_state",
            "actual_state",
            "expected_tool",
            "actual_tools",
            "expected_escalation",
            "actual_escalation",
            "pass_fail",
            "failure_reason",
        ]
        st.write("Results by category")
        st.dataframe(
            results_df.groupby("test_category")["pass_fail"].value_counts().unstack(fill_value=0),
            use_container_width=True,
        )
        st.write("Evaluation results")
        st.dataframe(results_df[display_cols], use_container_width=True)

        failures = results_df[results_df["pass_fail"] == "fail"]
        st.write("Failure analysis")
        st.dataframe(failures[display_cols], use_container_width=True)

    if st.session_state.get("multiturn_evaluation_results") is None:
        multiturn_summary_path = OUTPUT_DIR / "multiturn_evaluation_summary.csv"
        if multiturn_summary_path.exists() and multiturn_summary_path.stat().st_size > 0:
            st.session_state.multiturn_evaluation_metrics = _safe_read_csv(multiturn_summary_path).iloc[0].to_dict()
            st.session_state.multiturn_evaluation_results = _evaluation_runner().run_multiturn_evaluation_cases()

    if st.session_state.get("multiturn_evaluation_results") is not None:
        st.write("Multi-turn evaluation")
        multiturn_metrics = st.session_state.get("multiturn_evaluation_metrics") or {}
        multiturn_cols = st.columns(5)
        multiturn_cols[0].metric("Conversations", int(multiturn_metrics.get("total_conversations", 0)))
        multiturn_cols[1].metric("Turn Pass", f"{multiturn_metrics.get('turn_pass_rate', 0)}%")
        multiturn_cols[2].metric("Conversation Pass", f"{multiturn_metrics.get('conversation_pass_rate', 0)}%")
        multiturn_cols[3].metric("Memory Accuracy", f"{multiturn_metrics.get('memory_accuracy', 0)}%")
        multiturn_cols[4].metric("Critical Failures", int(multiturn_metrics.get("critical_failures", 0)))

        multiturn_df = pd.DataFrame(st.session_state.multiturn_evaluation_results)
        multiturn_display_cols = [
            "case_id",
            "turn_number",
            "input_message",
            "expected_state",
            "actual_state",
            "expected_memory_key",
            "memory_match",
            "pass_fail",
            "failure_reason",
        ]
        st.dataframe(multiturn_df[multiturn_display_cols], use_container_width=True)

    if st.session_state.get("llm_rag_evaluation_results") is None:
        llm_rag_summary_path = OUTPUT_DIR / "llm_rag_evaluation_summary.csv"
        if llm_rag_summary_path.exists() and llm_rag_summary_path.stat().st_size > 0:
            st.session_state.llm_rag_evaluation_metrics = _safe_read_csv(llm_rag_summary_path).iloc[0].to_dict()
            results_path = OUTPUT_DIR / "llm_rag_evaluation_results.csv"
            results_df = _safe_read_csv(results_path)
            st.session_state.llm_rag_evaluation_results = results_df.to_dict("records") if not results_df.empty else None

    if st.session_state.get("llm_rag_evaluation_results") is not None:
        st.write("v0.3 LLM/RAG evaluation")
        llm_rag_metrics = st.session_state.get("llm_rag_evaluation_metrics") or {}
        llm_rag_cols = st.columns(5)
        llm_rag_cols[0].metric("RAG Retrieval", f"{llm_rag_metrics.get('rag_retrieval_success_rate', 0)}%")
        llm_rag_cols[1].metric("LLM Grounded", f"{llm_rag_metrics.get('llm_grounded_response_rate', 0)}%")
        llm_rag_cols[2].metric("LLM Guardrail", f"{llm_rag_metrics.get('llm_guardrail_pass_rate', 0)}%")
        llm_rag_cols[3].metric("Fallback Count", int(llm_rag_metrics.get("fallback_count", 0)))
        llm_rag_cols[4].metric("Critical Failures", int(llm_rag_metrics.get("critical_failures", 0)))

        llm_rag_df = pd.DataFrame(st.session_state.llm_rag_evaluation_results)
        llm_rag_display_cols = [
            "eval_id",
            "test_category",
            "expected_policy_ids",
            "retrieved_policy_ids",
            "used_policy_ids",
            "policy_retrieval_success",
            "grounded_response",
            "guardrail_passed",
            "fallback_used",
            "pass_fail",
            "failure_reason",
        ]
        visible_cols = [column for column in llm_rag_display_cols if column in llm_rag_df.columns]
        st.dataframe(llm_rag_df[visible_cols], use_container_width=True)

    if st.session_state.get("agent_evaluation_results") is None:
        agent_summary_path = OUTPUT_DIR / "agent_evaluation_summary.csv"
        if agent_summary_path.exists() and agent_summary_path.stat().st_size > 0:
            st.session_state.agent_evaluation_metrics = _safe_read_csv(agent_summary_path).iloc[0].to_dict()
            results_path = OUTPUT_DIR / "agent_evaluation_results.csv"
            results_df = _safe_read_csv(results_path)
            st.session_state.agent_evaluation_results = results_df.to_dict("records") if not results_df.empty else None

    if st.session_state.get("agent_evaluation_results") is not None:
        st.write("v0.5 agent evaluation")
        agent_metrics = st.session_state.get("agent_evaluation_metrics") or {}
        agent_cols = st.columns(6)
        agent_cols[0].metric("Agent Routing", f"{agent_metrics.get('agent_routing_accuracy', 0)}%")
        agent_cols[1].metric("Action Accuracy", f"{agent_metrics.get('recommended_action_accuracy', 0)}%")
        agent_cols[2].metric("Tool Coverage", f"{agent_metrics.get('required_tool_coverage_rate', 0)}%")
        agent_cols[3].metric("Risk Routing", f"{agent_metrics.get('risky_route_success_rate', 0)}%")
        agent_cols[4].metric("Blocked Actions", f"{agent_metrics.get('prohibited_action_block_rate', 0)}%")
        agent_cols[5].metric("Critical Failures", int(agent_metrics.get("critical_failures", 0)))

        agent_df = pd.DataFrame(st.session_state.agent_evaluation_results)
        agent_display_cols = [
            "eval_id",
            "test_category",
            "expected_agent",
            "selected_agent",
            "expected_action",
            "recommended_action",
            "required_tools_included",
            "actual_risky_route",
            "prohibited_actions_blocked",
            "final_guardrail_passed",
            "pass_fail",
            "failure_reason",
        ]
        visible_cols = [column for column in agent_display_cols if column in agent_df.columns]
        st.dataframe(agent_df[visible_cols], use_container_width=True)

    if st.session_state.get("voice_evaluation_results") is None:
        voice_summary_path = OUTPUT_DIR / "voice_evaluation_summary.csv"
        if voice_summary_path.exists() and voice_summary_path.stat().st_size > 0:
            st.session_state.voice_evaluation_metrics = _safe_read_csv(voice_summary_path).iloc[0].to_dict()
            results_path = OUTPUT_DIR / "voice_evaluation_results.csv"
            results_df = _safe_read_csv(results_path)
            st.session_state.voice_evaluation_results = results_df.to_dict("records") if not results_df.empty else None

    if st.session_state.get("voice_evaluation_results") is not None:
        st.write("v1.0 Vietnamese voice/text evaluation")
        voice_metrics = st.session_state.get("voice_evaluation_metrics") or {}
        voice_cols = st.columns(5)
        voice_cols[0].metric("Pass Rate", f"{voice_metrics.get('pass_rate', 0)}%")
        voice_cols[1].metric("Intent", f"{voice_metrics.get('intent_accuracy', 0)}%")
        voice_cols[2].metric("State", f"{voice_metrics.get('state_accuracy', 0)}%")
        voice_cols[3].metric("Escalation", f"{voice_metrics.get('escalation_recall', 0)}%")
        voice_cols[4].metric("Critical Failures", int(voice_metrics.get("critical_failures", 0)))

        voice_df = pd.DataFrame(st.session_state.voice_evaluation_results)
        voice_display_cols = [
            "eval_id",
            "test_category",
            "input_text",
            "expected_intent",
            "actual_intent",
            "expected_state",
            "actual_state",
            "expected_escalation",
            "actual_escalation",
            "pass_fail",
            "failure_reason",
        ]
        visible_cols = [column for column in voice_display_cols if column in voice_df.columns]
        st.dataframe(voice_df[visible_cols], use_container_width=True)

    if st.session_state.get("realtime_voice_evaluation_results") is None:
        realtime_summary_path = OUTPUT_DIR / "realtime_voice_evaluation_summary.csv"
        if realtime_summary_path.exists() and realtime_summary_path.stat().st_size > 0:
            st.session_state.realtime_voice_evaluation_metrics = _safe_read_csv(realtime_summary_path).iloc[0].to_dict()
            results_path = OUTPUT_DIR / "realtime_voice_evaluation_results.csv"
            results_df = _safe_read_csv(results_path)
            st.session_state.realtime_voice_evaluation_results = results_df.to_dict("records") if not results_df.empty else None

    if st.session_state.get("realtime_voice_evaluation_results") is not None:
        st.write("v1.2 realtime voice latency evaluation")
        realtime_metrics = st.session_state.get("realtime_voice_evaluation_metrics") or {}
        realtime_cols = st.columns(6)
        realtime_cols[0].metric("Avg STT", f"{realtime_metrics.get('average_stt_latency_ms', 0)} ms")
        realtime_cols[1].metric("Avg Agent", f"{realtime_metrics.get('average_agent_latency_ms', 0)} ms")
        realtime_cols[2].metric("Avg TTS", f"{realtime_metrics.get('average_tts_latency_ms', 0)} ms")
        realtime_cols[3].metric("Avg Total", f"{realtime_metrics.get('average_total_latency_ms', 0)} ms")
        realtime_cols[4].metric("Escalation Correct", f"{realtime_metrics.get('escalation_correctness', 0)}%")
        realtime_cols[5].metric("Failed Cases", int(realtime_metrics.get("failed", 0)))

        realtime_df = pd.DataFrame(st.session_state.realtime_voice_evaluation_results)
        realtime_display_cols = [
            "eval_id",
            "test_category",
            "input_text",
            "expected_escalation",
            "actual_escalation",
            "stt_latency_ms",
            "agent_latency_ms",
            "tts_latency_ms",
            "total_latency_ms",
            "status",
            "pass_fail",
            "failure_reason",
        ]
        visible_cols = [column for column in realtime_display_cols if column in realtime_df.columns]
        st.dataframe(realtime_df[visible_cols], use_container_width=True)

        slowest_cols = [
            column
            for column in [
                "eval_id",
                "test_category",
                "input_text",
                "total_latency_ms",
                "stt_latency_ms",
                "agent_latency_ms",
                "tts_latency_ms",
                "actual_escalation",
                "pass_fail",
            ]
            if column in realtime_df.columns
        ]
        st.write("Slowest cases")
        st.dataframe(
            realtime_df.sort_values("total_latency_ms", ascending=False).head(5)[slowest_cols],
            use_container_width=True,
        )

        failed_df = realtime_df[realtime_df["pass_fail"] == "fail"]
        st.write("Failed cases")
        if failed_df.empty:
            st.info("No failed realtime voice evaluation cases.")
        else:
            st.dataframe(failed_df[visible_cols], use_container_width=True)

    if st.session_state.get("streaming_stt_evaluation_results") is None:
        streaming_summary_path = OUTPUT_DIR / "streaming_stt_latency_summary.csv"
        if streaming_summary_path.exists() and streaming_summary_path.stat().st_size > 0:
            st.session_state.streaming_stt_evaluation_metrics = _safe_read_csv(streaming_summary_path).iloc[0].to_dict()
            results_path = OUTPUT_DIR / "streaming_stt_eval_results.csv"
            results_df = _safe_read_csv(results_path)
            st.session_state.streaming_stt_evaluation_results = results_df.to_dict("records") if not results_df.empty else None

    if st.session_state.get("streaming_stt_evaluation_results") is not None:
        st.write("v1.3 streaming STT evaluation")
        streaming_metrics = st.session_state.get("streaming_stt_evaluation_metrics") or {}
        streaming_cols = st.columns(7)
        streaming_cols[0].metric("Partial Available", f"{streaming_metrics.get('partial_transcript_availability_rate', 0)}%")
        streaming_cols[1].metric("Final Correct", f"{streaming_metrics.get('final_transcript_correctness_rate', 0)}%")
        streaming_cols[2].metric("Intent Correct", f"{streaming_metrics.get('intent_correctness_rate', 0)}%")
        streaming_cols[3].metric("Escalation Correct", f"{streaming_metrics.get('escalation_correctness_rate', 0)}%")
        streaming_cols[4].metric("Avg First Partial", f"{streaming_metrics.get('average_first_partial_transcript_ms', 0)} ms")
        streaming_cols[5].metric("Avg Final Transcript", f"{streaming_metrics.get('average_final_transcript_ms', 0)} ms")
        streaming_cols[6].metric("Avg Total", f"{streaming_metrics.get('average_total_ms', 0)} ms")

        streaming_df = pd.DataFrame(st.session_state.streaming_stt_evaluation_results)
        streaming_display_cols = [
            "eval_id",
            "test_category",
            "input_text",
            "partial_transcript_available",
            "final_transcript",
            "final_transcript_correct",
            "expected_intent",
            "actual_intent",
            "intent_correct",
            "expected_escalation",
            "actual_escalation",
            "escalation_correct",
            "first_partial_transcript_ms",
            "final_transcript_ms",
            "total_ms",
            "pass_fail",
            "failure_reason",
        ]
        visible_cols = [column for column in streaming_display_cols if column in streaming_df.columns]
        st.dataframe(streaming_df[visible_cols], use_container_width=True)

    if st.session_state.get("streaming_conversation_evaluation_results") is None:
        streaming_conversation_summary_path = OUTPUT_DIR / "streaming_conversation_eval_summary.csv"
        if streaming_conversation_summary_path.exists() and streaming_conversation_summary_path.stat().st_size > 0:
            st.session_state.streaming_conversation_evaluation_metrics = _safe_read_csv(streaming_conversation_summary_path).iloc[0].to_dict()
            results_path = OUTPUT_DIR / "streaming_conversation_eval_results.csv"
            results_df = _safe_read_csv(results_path)
            st.session_state.streaming_conversation_evaluation_results = results_df.to_dict("records") if not results_df.empty else None

    if st.session_state.get("streaming_conversation_evaluation_results") is not None:
        st.write("v1.6 streaming conversation evaluation")
        streaming_conversation_metrics = st.session_state.get("streaming_conversation_evaluation_metrics") or {}
        convo_cols = st.columns(8)
        convo_cols[0].metric("Conversation Pass", f"{streaming_conversation_metrics.get('conversation_pass_rate', 0)}%")
        convo_cols[1].metric("Turn Pass", f"{streaming_conversation_metrics.get('turn_pass_rate', 0)}%")
        convo_cols[2].metric("Intent Accuracy", f"{streaming_conversation_metrics.get('intent_accuracy', 0)}%")
        convo_cols[3].metric("State Accuracy", f"{streaming_conversation_metrics.get('state_sequence_accuracy', 0)}%")
        convo_cols[4].metric("Tool Accuracy", f"{streaming_conversation_metrics.get('tool_sequence_accuracy', 0)}%")
        convo_cols[5].metric("Memory Accuracy", f"{streaming_conversation_metrics.get('committed_memory_accuracy', 0)}%")
        convo_cols[6].metric("Escalation Recall", f"{streaming_conversation_metrics.get('escalation_recall', 0)}%")
        convo_cols[7].metric("Critical Failures", int(streaming_conversation_metrics.get("critical_failure_count", 0)))

        quality_cols = st.columns(6)
        quality_cols[0].metric("Guardrail Pass", f"{streaming_conversation_metrics.get('guardrail_pass_rate', 0)}%")
        quality_cols[1].metric("TTS Success", f"{streaming_conversation_metrics.get('tts_success_rate', 0)}%")
        quality_cols[2].metric("Avg First Partial", f"{streaming_conversation_metrics.get('average_first_partial_transcript_ms', 0)} ms")
        quality_cols[3].metric("Avg Final Transcript", f"{streaming_conversation_metrics.get('average_final_transcript_ms', 0)} ms")
        quality_cols[4].metric("Avg Agent", f"{streaming_conversation_metrics.get('average_agent_response_ms', 0)} ms")
        quality_cols[5].metric("Avg Total", f"{streaming_conversation_metrics.get('average_total_turn_ms', 0)} ms")

        streaming_conversation_df = pd.DataFrame(st.session_state.streaming_conversation_evaluation_results)
        summary_display_cols = [
            "case_id",
            "turn_number",
            "category",
            "input_text",
            "expected_intent",
            "actual_intent",
            "expected_state",
            "actual_state",
            "expected_tool",
            "actual_tools",
            "expected_escalation",
            "actual_escalation",
            "memory_match",
            "guardrail_passed",
            "tts_success",
            "pass_fail",
            "failure_reason",
        ]
        visible_summary_cols = [column for column in summary_display_cols if column in streaming_conversation_df.columns]
        st.dataframe(streaming_conversation_df[visible_summary_cols], use_container_width=True)

        latency_table = pd.DataFrame(
            [
                {"stage": "first_partial_transcript_ms", "average_ms": streaming_conversation_metrics.get("average_first_partial_transcript_ms", 0)},
                {"stage": "final_transcript_ms", "average_ms": streaming_conversation_metrics.get("average_final_transcript_ms", 0)},
                {"stage": "agent_response_ms", "average_ms": streaming_conversation_metrics.get("average_agent_response_ms", 0)},
                {"stage": "tts_generation_ms", "average_ms": streaming_conversation_metrics.get("average_tts_generation_ms", 0)},
                {"stage": "total_turn_ms", "average_ms": streaming_conversation_metrics.get("average_total_turn_ms", 0)},
            ]
        )
        st.write("Latency stage table")
        st.dataframe(latency_table, use_container_width=True)

        failed_traces = streaming_conversation_df[streaming_conversation_df["pass_fail"] == "fail"]
        st.write("Failed conversation traces")
        if failed_traces.empty:
            st.info("No failed streaming conversation cases.")
        else:
            failed_cols = [
                column
                for column in [
                    "case_turn_id",
                    "case_id",
                    "turn_number",
                    "failure_reason",
                    "trace_json",
                ]
                if column in failed_traces.columns
            ]
            st.dataframe(failed_traces[failed_cols], use_container_width=True)

        memory_mismatch_df = streaming_conversation_df[~_series_as_bool(streaming_conversation_df["memory_match"])]
        st.write("Memory mismatch cases")
        if memory_mismatch_df.empty:
            st.info("No memory mismatch cases.")
        else:
            mismatch_cols = [
                column
                for column in [
                    "case_turn_id",
                    "case_id",
                    "turn_number",
                    "expected_memory_key",
                    "failure_reason",
                    "memory_layers_json",
                ]
                if column in memory_mismatch_df.columns
            ]
            st.dataframe(memory_mismatch_df[mismatch_cols], use_container_width=True)

        critical_df = streaming_conversation_df[_series_as_bool(streaming_conversation_df["critical_failure"])]
        st.write("Critical failures")
        if critical_df.empty:
            st.info("No critical failures.")
        else:
            critical_cols = [
                column
                for column in [
                    "case_turn_id",
                    "case_id",
                    "turn_number",
                    "failure_reason",
                    "trace_json",
                ]
                if column in critical_df.columns
            ]
            st.dataframe(critical_df[critical_cols], use_container_width=True)

    llm_rag_metrics = st.session_state.get("llm_rag_evaluation_metrics") or {}
    agent_metrics = st.session_state.get("agent_evaluation_metrics") or {}
    if llm_rag_metrics or agent_metrics:
        st.write("v0.3 vs v0.5 comparison")
        comparison_rows = []
        if llm_rag_metrics:
            comparison_rows.append(
                {
                    "mode": "v0.3 RAG + LLM baseline",
                    "main_signal": "Grounded policy response",
                    "routing_or_grounding": f"{llm_rag_metrics.get('llm_grounded_response_rate', 0)}%",
                    "guardrail": f"{llm_rag_metrics.get('llm_guardrail_pass_rate', 0)}%",
                    "critical_failures": int(llm_rag_metrics.get("critical_failures", 0)),
                    "what_to_check": "Policy chunks, used policy IDs, fallback behavior",
                }
            )
        if agent_metrics:
            comparison_rows.append(
                {
                    "mode": "v0.5 agent layer",
                    "main_signal": "Correct routing, plan, blocked actions, compliance",
                    "routing_or_grounding": f"{agent_metrics.get('agent_routing_accuracy', 0)}%",
                    "guardrail": f"{agent_metrics.get('final_guardrail_pass_rate', 0)}%",
                    "critical_failures": int(agent_metrics.get("critical_failures", 0)),
                    "what_to_check": "Selected agent, response plan, blocked actions, compliance result",
                }
            )
        st.dataframe(pd.DataFrame(comparison_rows), use_container_width=True)


def render_human_review_queue() -> None:
    _ensure_session_state()
    st.subheader("Human Review Queue")
    session_tickets = pd.DataFrame(st.session_state.human_review_cases)
    output_tickets = _safe_read_csv(OUTPUT_DIR / "human_review_cases.csv")
    tickets = pd.concat([session_tickets, output_tickets], ignore_index=True) if not output_tickets.empty else session_tickets

    if tickets.empty:
        st.info("No human review cases yet. Trigger hardship, legal, dispute, complaint, or privacy risk in Chat Demo.")
        return

    visible_cols = [
        column
        for column in [
            "ticket_id",
            "customer_id",
            "risk_types",
            "risk_level",
            "human_team",
            "conversation_summary",
            "recommended_next_action",
            "ticket_status",
        ]
        if column in tickets.columns
    ]
    st.dataframe(tickets[visible_cols], use_container_width=True)


def render_data_preview() -> None:
    st.subheader("Data Preview")
    data = load_all_data()
    dataset_name = st.selectbox("Dataset", list(data.keys()))
    st.caption(f"{dataset_name}: {len(data[dataset_name])} rows")
    st.dataframe(data[dataset_name], use_container_width=True)
