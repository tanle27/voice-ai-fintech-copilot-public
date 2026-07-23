from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.ui_sections import render_human_review_queue


st.set_page_config(page_title="Human Review Queue", layout="wide")
render_human_review_queue()
