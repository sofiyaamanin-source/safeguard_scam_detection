import streamlit as st

EXAMPLES = {
    "aid": "Tahniah! Anda layak menerima bantuan RM500. Klik pautan ini segera.",
    "court": "AMARAN: Anda mempunyai kes mahkamah. Hubungi nombor ini sekarang.",
    "bank": "URGENT: Your bank account is suspended. Verify your details immediately.",
    "parcel": "Your parcel is held. Pay RM45 clearance fee to arrange delivery.",
    "legitimate": "Hi, our group meeting starts at 3pm today.",
}


def set_example(key):
    st.session_state["message_text"] = EXAMPLES[key]
    st.session_state.pop("submitted_text", None)


def show_user_scanner():
    left, main, right = st.columns([1, 3, 1])
    with main:
        st.title("Safeguard — Malaysian Message Scam Detection Engine")
        st.write("Analyze Malay, English or mixed-language text messages.")
        st.caption("Paste messages from any platform. Automatic platform access is not enabled.")
        st.divider()

        with st.container(border=True):
            st.subheader("📨 Input Message")
            message = st.text_area(
                "Enter or paste a message:",
                placeholder="Paste your message here...",
                height=175,
                key="message_text",
            )
            st.caption("Privacy: when the actual ML model is connected, completed "
                       "scans will be saved in the Safeguard database for administrator review. "
                       "Avoid entering unnecessary personal information.")
            st.checkbox("I understand that completed scan messages and results will be stored",
                        key="storage_ack")
            if st.button("⚡ Run Diagnostic Scan", type="primary",
                         use_container_width=True):
                if not message.strip():
                    st.session_state.pop("submitted_text", None)
                    st.warning("Please enter a message before scanning.")
                elif not st.session_state.storage_ack:
                    st.warning("Please acknowledge the storage notice before scanning.")
                else:
                    st.session_state["submitted_text"] = message

        if (message.strip() and
            st.session_state.get("submitted_text") == message and
            st.session_state.get("storage_ack")):
            st.info("Message received. The ML model is not connected yet, "
                    "so no classification or database analysis record was created.")
            with st.expander("Preprocessing Pipeline Logs"):
                st.write("Normalization, tokens, and real model output will appear "
                         "after ML integration.")

        with st.expander("📖 Reference Example Templates", expanded=True):
            st.caption("Select a template to fill the message box.")
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**Malay**")
                st.button("Bantuan Example", on_click=set_example,
                          args=("aid",), use_container_width=True)
                st.button("Mahkamah Example", on_click=set_example,
                          args=("court",), use_container_width=True)
            with c2:
                st.markdown("**English**")
                st.button("Bank Alert", on_click=set_example,
                          args=("bank",), use_container_width=True)
                st.button("Parcel Delivery", on_click=set_example,
                          args=("parcel",), use_container_width=True)
            st.button("Legitimate Message Example", on_click=set_example,
                      args=("legitimate",), use_container_width=True)

        st.divider()
        st.subheader("Result Display Previews")
        st.caption("Visual previews only — NOT predictions from the ML model.")
        if st.checkbox("Show result design preview"):
            view = st.radio("Result style", ["Scam Warning", "Legitimate Message"],
                            horizontal=True)
            with st.container(border=True):
                if view == "Scam Warning":
                    st.error("🚨 ALERT: SCAM DETECTED — DESIGN PREVIEW")
                    st.write("Example verdict: Suspicious message")
                else:
                    st.success("✅ MESSAGE APPEARS SAFE — DESIGN PREVIEW")
                    st.write("Example verdict: Legitimate message")
                st.caption("Actual scores will be shown after ML integration.")

        st.divider()
        st.caption("Safeguard | Streamlit interface prototype")
