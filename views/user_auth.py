"""Step 19: user login / register page, with optional Google sign-in."""

import streamlit as st

from auth import get_or_create_google_user, register_user, verify_user


def google_configured():
    """True when .streamlit/secrets.toml has an [auth.google] section."""
    try:
        return "auth" in st.secrets and "google" in st.secrets["auth"]
    except Exception:  # no secrets.toml or unreadable
        return False


def _google_identity():
    user = getattr(st, "user", None)
    try:
        if user is not None and user.is_logged_in:
            return user.get("email"), user.get("name")
    except Exception:
        pass
    return None, None


def current_user():
    """The signed-in Safeguard user (dict) or None. Also finishes Google sign-in."""
    user = st.session_state.get("user")
    if user:
        return user
    if google_configured():
        email, name = _google_identity()
        if email:
            try:
                user = get_or_create_google_user(email, name)
            except Exception as exc:
                st.error(f"Google sign-in worked, but the account could not be saved "
                         f"({type(exc).__name__}). Has the Step 19 database migration been run?")
                return None
            st.session_state["user"] = user
            return user
    return None


def log_out_user():
    user = st.session_state.pop("user", None)
    for key in ("result", "message_text", "storage_ack", "confirm_erase"):
        st.session_state.pop(key, None)
    if user and user.get("auth_provider") == "google" and google_configured():
        st.logout()          # also clears Google's login cookie, then reruns
    st.rerun()


def show_user_auth():
    left, center, right = st.columns([1, 2, 1])
    with center:
        st.title("🛡️ Welcome to Safeguard")
        st.write("Sign in to scan Malay, English or mixed-language messages for scam patterns. "
                 "Your scans are saved to your account so you can download reports or erase "
                 "them later.")

        with st.container(border=True):
            if google_configured():
                if st.button("Sign in with Google", icon=":material/account_circle:",
                             width="stretch", key="google_login"):
                    st.login("google")
            else:
                st.button("Sign in with Google", icon=":material/account_circle:",
                          width="stretch", disabled=True, key="google_login_disabled")
                st.caption("Google sign-in is not set up yet on this computer. "
                           "See README_Google_Login.txt.")
            st.markdown("<div style='text-align:center;color:grey'>or use your email</div>",
                        unsafe_allow_html=True)

            login_tab, register_tab = st.tabs(["Log in", "Register"])
            with login_tab:
                with st.form("user_login_form"):
                    email = st.text_input("Email")
                    password = st.text_input("Password", type="password")
                    submitted = st.form_submit_button("Log in", type="primary",
                                                      width="stretch")
                if submitted:
                    try:
                        user = verify_user(email, password)
                    except Exception as exc:
                        st.error(f"Could not reach the database ({type(exc).__name__}).")
                        user = None
                    else:
                        if user is None:
                            st.error("Incorrect email or password. If you registered with "
                                     "Google, use 'Sign in with Google'.")
                    if user:
                        st.session_state["user"] = user
                        st.rerun()

            with register_tab:
                with st.form("user_register_form", clear_on_submit=False):
                    name = st.text_input("Name")
                    reg_email = st.text_input("Email", key="reg_email")
                    reg_password = st.text_input("Password (at least 8 characters)",
                                                 type="password", key="reg_password")
                    reg_confirm = st.text_input("Confirm password", type="password",
                                                key="reg_confirm")
                    created = st.form_submit_button("Create account", type="primary",
                                                    width="stretch")
                if created:
                    try:
                        user = register_user(reg_email, name, reg_password, reg_confirm)
                    except ValueError as exc:
                        st.error(str(exc))
                    except Exception as exc:
                        st.error(f"Could not create the account ({type(exc).__name__}).")
                    else:
                        st.session_state["user"] = user
                        st.success("Account created.")
                        st.rerun()

        st.caption("Passwords are stored only as salted scrypt hashes. Safeguard is a UiTM FYP "
                   "prototype; avoid reusing an important password.")
