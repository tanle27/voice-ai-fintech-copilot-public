from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.ui_sections import render_evaluation_dashboard


st.set_page_config(page_title="Evaluation Dashboard", layout="wide")
render_evaluation_dashboard()
