import streamlit as st

from database import initialize_database, missing_tables
from database_ml import init_ml_tables
from views.admin_dashboard import show_admin_dashboard
from views.admin_experiments import show_admin_experiments
from views.admin_reports import show_admin_reports
from views.admin_retrain import show_admin_retrain
from views.login import show_login
from views.admin_common import admin_logout
from views.ui import sidebar_footer
from views.user_auth import current_user, log_out_user
from views.user_history import show_user_history
from views.user_scanner import show_user_scanner
from views.user_tips import show_user_tips

st.set_page_config(page_title="Safeguard", page_icon=":material/shield:", layout="wide",
                   initial_sidebar_state="expanded")
initialize_database()
init_ml_tables()

# Supabase tables for Step 19 are created once with the migration SQL file.
if "schema_missing" not in st.session_state:
    try:
        st.session_state["schema_missing"] = missing_tables()
    except Exception:
        st.session_state["schema_missing"] = []      # connection problems are shown later
if st.session_state["schema_missing"]:
    st.error("The Supabase database is missing: " + ", ".join(st.session_state["schema_missing"]) +
             ". Run Safeguard_Supabase_Migration_Step19_Users_Reports.sql in Supabase › SQL Editor, "
             "then refresh this page.")

user = current_user()
admin = st.session_state.get("admin_authenticated", False)


# Page functions (st.Page needs functions without arguments)
def scan_page():
    show_user_scanner(current_user(), log_out_user)


def history_page():
    show_user_history(current_user(), log_out_user)


def tips_page():
    show_user_tips(current_user(), log_out_user)


def sign_in_page():
    show_login()


if admin:
    st.logo("static/logo_admin.svg", size="large", icon_image="static/logo.svg")
    pages = [
        st.Page(show_admin_dashboard, title="History logs", icon=":material/history:",
                url_path="admin-history", default=True),
        st.Page(show_admin_experiments, title="Experiments", icon=":material/science:",
                url_path="admin-experiments"),
        st.Page(show_admin_reports, title="Reports", icon=":material/description:",
                url_path="admin-reports"),
        st.Page(show_admin_retrain, title="Retrain model", icon=":material/model_training:",
                url_path="admin-retrain"),
    ]
    nav = st.navigation(pages, position="sidebar")
    sidebar_footer(admin_logout, "Administrator only",
                   "Messages may contain personal information. Prototype sign-in: add more "
                   "protection before public deployment.")
elif user:
    st.logo("static/logo_user.svg", size="large", icon_image="static/logo.svg")
    scan = st.Page(scan_page, title="Check a message", icon=":material/shield:",
                   url_path="check", default=True)
    st.session_state["scan_page"] = scan
    pages = [scan,
             st.Page(history_page, title="My history", icon=":material/history:",
                     url_path="history"),
             st.Page(tips_page, title="Safety tips", icon=":material/lightbulb:",
                     url_path="tips")]
    nav = st.navigation(pages, position="sidebar")
    sidebar_footer(log_out_user, "Lost money to a scam?",
                   "Call the National Scam Response Centre at 997 as soon as possible.")
else:
    nav = st.navigation([st.Page(sign_in_page, title="Sign in", icon=":material/login:",
                                 url_path="sign-in", default=True)], position="hidden")

nav.run()
