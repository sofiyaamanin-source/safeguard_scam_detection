import streamlit as st
from auth import verify_admin


def show_admin_login():
    left, center, right = st.columns([1, 2, 1])
    with center:
        st.title("🔐 Administrator Login")
        st.caption("Only authorized administrators may view analysis records.")
        st.info("New setup? Create an account once in your VS Code terminal: "
                "`python setup_admin.py`.")

        with st.form("admin_login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Log in", type="primary",
                                              use_container_width=True)

        if submitted:
            if verify_admin(username, password):
                st.session_state["admin_authenticated"] = True
                st.session_state["admin_username"] = username.strip()
                st.rerun()
            else:
                st.error("Incorrect username or password.")
        st.caption("Prototype authentication; additional security is needed before public hosting.")
