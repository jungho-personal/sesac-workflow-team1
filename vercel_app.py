"""Vercel에서 기존 Streamlit 화면을 ASGI 앱으로 실행합니다."""

from pathlib import Path

import streamlit as st

app = st.App(str(Path(__file__).with_name("app.py")))
