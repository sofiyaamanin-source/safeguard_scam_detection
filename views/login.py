"""One sign-in page for users and administrators (Step 20; FindTag style in Step 23).

Google sign-in was removed in Step 23 at the developer's request.
"""

import streamlit as st

from auth import register_user, verify_admin, verify_user
from views.ui import esc, icon, inject_css


def _sign_in(identifier, password):
    """Users sign in with their email; administrators with their admin username."""
    identifier = (identifier or "").strip()
    if not identifier or not password:
        return "Enter your email (or admin username) and password."
    try:
        if "@" in identifier:
            user = verify_user(identifier, password)
            if user:
                st.session_state.pop("admin_authenticated", None)
                st.session_state["user"] = user
                return None
        if verify_admin(identifier, password):
            st.session_state.pop("user", None)
            st.session_state["admin_authenticated"] = True
            st.session_state["admin_username"] = identifier
            return None
    except Exception as exc:
        return f"Could not reach the database ({type(exc).__name__}). Check your connection."
    return "That email/username and password don't match."


def show_login():
    inject_css()
    st.markdown("<style>.block-container{max-width:1180px;padding-top:2rem}</style>",
                unsafe_allow_html=True)
    st.markdown('<div class="sg-brand"><img src="app/static/logo.svg" alt="">Safeguard</div>',
                unsafe_allow_html=True)
    side, form = st.columns([1.05, 1], gap="large", vertical_alignment="center")

    with side:
        tick = icon("check", 18)
        st.markdown(f"""
<div class="sg-auth-side">
  <div class="sg-pill" style="align-self:flex-start">{icon("shield", 14)} Malay and English scam checker</div>
  <h2>Check a message<br>before you trust it.</h2>
  <p>Paste any SMS or WhatsApp message. Safeguard tells you how likely it is to be a scam
  and what to do next.</p>
  <ul>
    <li>{tick} Works with Malay, English and mixed messages</li>
    <li>{tick} Reads emoji tricks like 🅱️ANK and 🎁</li>
    <li>{tick} One sign-in for users and administrators</li>
  </ul>
  <div class="sg-bubble-row">
    <div class="sg-bubble">{esc("Akaun anda telah disekat. Sila sahkan maklumat di http://bit.ly/... dalam masa 24 jam.")}</div>
    <span class="sg-tag" style="background:#C0262D">Likely a scam</span>
  </div>
</div>""", unsafe_allow_html=True)

    with form:
        with st.container(border=True):
            sign_in_tab, register_tab = st.tabs(["Log in", "Create account"])
            with sign_in_tab:
                st.markdown("### Welcome back")
                st.caption("Users: your email. Administrators: your admin username.")
                with st.form("sign_in_form", border=False):
                    identifier = st.text_input("Email or admin username",
                                               placeholder="you@example.com")
                    password = st.text_input("Password", type="password")
                    submitted = st.form_submit_button("Log in", type="primary", width="stretch")
                if submitted:
                    error = _sign_in(identifier, password)
                    if error:
                        st.error(error)
                    else:
                        st.rerun()

            with register_tab:
                st.markdown("### Create your account")
                st.caption("Free. Your checked messages are kept in your own history.")
                with st.form("register_form", border=False):
                    name = st.text_input("Your name")
                    email = st.text_input("Email", key="reg_email", placeholder="you@example.com")
                    pw = st.text_input("Password", type="password", key="reg_password",
                                       help="At least 8 characters.")
                    pw2 = st.text_input("Confirm password", type="password", key="reg_confirm")
                    created = st.form_submit_button("Create account", type="primary",
                                                    width="stretch")
                if created:
                    try:
                        user = register_user(email, name, pw, pw2)
                    except ValueError as exc:
                        st.error(str(exc))
                    except Exception as exc:
                        st.error(f"Could not create the account ({type(exc).__name__}).")
                    else:
                        st.session_state.pop("admin_authenticated", None)
                        st.session_state["user"] = user
                        st.rerun()

    st.caption("Safeguard is a UiTM final-year project prototype. Results are estimates, not a "
               "guarantee. Passwords are stored only as salted scrypt hashes.")
