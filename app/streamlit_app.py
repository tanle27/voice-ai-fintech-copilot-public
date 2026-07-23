from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from app.ui_sections import (
    render_barge_in_voice_prototype,
    render_chat_demo,
    render_conversation_trace,
    render_customer_profile,
    render_data_preview,
    render_evaluation_dashboard,
    render_human_review_queue,
    render_realtime_voice_prototype,
    render_streaming_stt_demo,
    render_speech_native_benchmark,
    render_voice_benchmark,
    render_voice_demo,
)


st.set_page_config(
    page_title="Voice AI Fintech Copilot",
    page_icon="",
    layout="wide",
)

st.title("Voice AI Fintech Sales & Collections Copilot")

tabs = st.tabs(
    [
        "Chat Demo",
        "Voice Demo",
        "Realtime Voice Prototype",
        "Streaming STT Demo",
        "Barge-in Voice Prototype",
        "Voice Benchmark",
        "Speech Native Benchmark",
        "Customer Profile",
        "Conversation Trace",
        "Evaluation Dashboard",
        "Human Review Queue",
        "Data Preview",
    ]
)

with tabs[0]:
    render_chat_demo()
with tabs[1]:
    render_voice_demo()
with tabs[2]:
    render_realtime_voice_prototype()
with tabs[3]:
    render_streaming_stt_demo()
with tabs[4]:
    render_barge_in_voice_prototype()
with tabs[5]:
    render_voice_benchmark()
with tabs[6]:
    render_speech_native_benchmark()
with tabs[7]:
    render_customer_profile()
with tabs[8]:
    render_conversation_trace()
with tabs[9]:
    render_evaluation_dashboard()
with tabs[10]:
    render_human_review_queue()
with tabs[11]:
    render_data_preview()
