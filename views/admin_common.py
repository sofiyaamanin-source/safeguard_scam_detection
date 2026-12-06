"""Shared admin helpers (login guard, page header, log out)."""
import streamlit as st

from ml_model import current_model_version
from views.ui import inject_css, topbar


def require_admin():
    # Defense-in-depth: do not show content just because a page function was called.
    if not st.session_state.get("admin_authenticated", False):
        st.error("Administrator login required.")
        st.stop()


def admin_logout():
    for key in ("admin_authenticated", "admin_username", "history_image", "retrain_candidate",
                "admin_report"):
        st.session_state.pop(key, None)
    st.rerun()


def admin_header(page_title, caption):
    inject_css()
    topbar(page_title, st.session_state.get("admin_username", "admin"), "Administrator")
    st.caption(f"{caption}. Model in use: {current_model_version()}")
