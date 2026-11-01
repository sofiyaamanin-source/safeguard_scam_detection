import streamlit as st
import pandas as pd

from database import count_analyses, delete_analysis, list_analyses


def show_admin_dashboard():
    # Defense-in-depth: do not show content just because this function was called.
    if not st.session_state.get("admin_authenticated", False):
        st.error("Administrator login required.")
        st.stop()

    top_left, top_right = st.columns([5, 1])
    with top_left:
        st.title("Safeguard — Admin Dashboard")
        st.caption("Experimental results and stored analysis history")
    with top_right:
        st.write("Welcome,", st.session_state.get("admin_username", "admin"))
        if st.button("Log out"):
            st.session_state.pop("admin_authenticated", None)
            st.session_state.pop("admin_username", None)
            st.rerun()

    st.warning("Prototype authentication: further protections are required before public deployment.")
    st.button("Retrain Core Model", disabled=True,
              help="Retraining is not yet implemented")

    exp1, exp2, exp3, history = st.tabs([
        "Experiment 1 · Baseline", "Experiment 2 · Bilingual",
        "Experiment 3 · Emoji", "Analysis History",
    ])

    with exp1:
        st.subheader("Global English SMS Baseline")
        st.caption("Previously recorded historical experiment; not live-evaluated here.")
        a, b, c = st.columns(3)
        a.metric("Reported accuracy", "95.16%")
        b.metric("Original dataset messages", "5,572")
        c.metric("Model connection", "Pending")
        st.info("No training-over-epochs chart: the classifier uses MultinomialNB, "
                "not epoch-based neural network training.")

    with exp2:
        st.subheader("Bilingual Model Challenge")
        st.caption("60 constructed challenge messages; not real-world accuracy.")
        a, b, c = st.columns(3)
        a.metric("Model A: Raw", "93.3%")
        b.metric("Model B: Original", "83.3%")
        c.metric("Model C: Validated", "85.0%")
        st.markdown("**Accuracy by language (20 examples per language)**")
        frame = pd.DataFrame({
            "Language": ["Malay", "English", "Mixed"],
            "A — Raw": [100, 85, 95],
            "B — Original": [80, 80, 90],
            "C — Validated": [85, 80, 90],
        }).set_index("Language")
        st.bar_chart(frame, y_label="Accuracy (%)")
        st.caption("100% held-out accuracy on the separate synthetic dataset does "
                   "not imply perfect classification of realistic messages.")

    with exp3:
        st.subheader("Emoji Normalization Evaluation")
        st.caption("Phase 4 concept emoji-to-word test, Model C, 60 constructed variants.")
        a, b, c = st.columns(3)
        a.metric("Original messages", "85.0%")
        b.metric("Emojis, no mapping", "86.7%")
        c.metric("Mapped concept emojis", "83.3%")
        st.warning("Unconditional concept mapping worsened accuracy in this test.")
        st.success("Character-level Unicode restoration passed seven standalone tests.")
        st.info("Classifier-level assessment of 🅱️UY N🅾️W normalization is pending.")

    with history:
        st.subheader("Saved Message Analyses")
        n = count_analyses()
        st.metric("Completed analyses saved", n)
        if n == 0:
            st.info("There are no saved analyses yet. That's expected until "
                    "the ML model is connected and completes a real prediction.")
        else:
            rows = list_analyses(limit=200)
            st.caption("Most recent 200 records (UTC timestamps). Messages may contain "
                       "sensitive information. Keep this page administrator-only.")
            st.dataframe(pd.DataFrame(rows), use_container_width=True,
                         hide_index=True)
            st.divider()
            st.markdown("**Delete an analysis record**")
            chosen_id = st.selectbox("Record ID", [r["id"] for r in rows])
            sure = st.checkbox("I confirm I want to permanently delete this record")
            if st.button("Delete selected record", disabled=not sure):
                if delete_analysis(chosen_id):
                    st.success("Record deleted.")
                    st.rerun()
