import streamlit as st

from database import initialize_database, backend
from views.user_scanner import show_user_scanner
from views.admin_login import show_admin_login
from views.admin_dashboard import show_admin_dashboard

st.set_page_config(page_title="Safeguard", page_icon="🛡️", layout="wide")
initialize_database()

with st.sidebar:
    st.title("🛡️ Safeguard")
    st.caption("Text-Based Scam Detection System")
    st.divider()
    destination = st.radio("Navigation", ["User Scanner", "Admin Dashboard"])
    st.divider()
    st.subheader("System Status")
    st.success("Interface: Ready")
    st.warning("ML Model: Not Connected")
    st.caption("Target languages: Malay, English, and mixed-language messages")
    st.divider()
    st.caption("Database: " + ("Supabase configured" if backend() == "postgresql" else "Local SQLite"))
    st.caption("UiTM FYP | Prototype")

if destination == "User Scanner":
    show_user_scanner()
elif st.session_state.get("admin_authenticated", False):
    show_admin_dashboard()
else:
    show_admin_login()
