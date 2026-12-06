from datetime import datetime, timezone

import streamlit as st

from database import delete_user_analysis, save_analysis, save_report
from ml_model import current_model_version, load_model
from reports import risk_band, user_result_pdf
from views.mcmc_report import mcmc_followup, reset_mcmc
from views.ui import card_head, hero, icon, inject_css, result_card, topbar

EXAMPLES = {
    "Bank alert (BM)": "Akaun Maybank anda telah disekat sementara. Sila sahkan maklumat anda "
                       "di http://maybank2u-verify.com dalam masa 24 jam.",
    "Parcel fee": "Your parcel is held. Pay RM45 clearance fee to arrange delivery: "
                  "https://poslaju-track.co",
    "Bantuan RM500": "Tahniah! Anda layak menerima bantuan RM500. Klik pautan ini segera.",
    "Mixed BM-English": "Hi customer, your akaun bank telah blocked. Sila click link ni untuk "
                        "verify segera.",
    "Emoji disguise": "🅰️CCOUNT suspended! Claim your 🎁 now 👉 http://bit.ly/verify-now",
    "Lunch plan": "Jom makan tengah hari nanti lepas kelas, saya belanja.",
    "Meeting": "Hi, our group meeting starts at 3pm today.",
}


def set_example():
    choice = st.session_state.get("example_pill")
    if choice:
        st.session_state["message_text"] = EXAMPLES[choice]
        st.session_state.pop("result", None)
    st.session_state["example_pill"] = None


def clear_message():
    st.session_state["message_text"] = ""
    st.session_state.pop("result", None)
    reset_mcmc()


def store_user_report(user, analysis, title, file_name):
    """download_button callback: keep a copy of the downloaded report in the database."""
    try:
        save_report("user_result", "user", user["email"], title, file_name, "application/pdf",
                    st.session_state[f"pdf_{analysis['id']}"],
                    summary=f"{analysis['prediction']} | record #{analysis['id']}",
                    user_id=user["id"], analysis_id=analysis["id"] if analysis["id"] else None)
        st.session_state["report_saved_msg"] = "Report downloaded and saved to your account."
    except Exception as exc:
        st.session_state["report_saved_msg"] = (f"Report downloaded, but it could not be saved "
                                                f"to the database ({type(exc).__name__}).")


def result_actions(user, analysis, top_terms=None, key_prefix="res"):
    """Download-report and erase-message controls for one saved scan."""
    record_id = analysis["id"]
    pdf = user_result_pdf(user, analysis, top_terms)
    st.session_state[f"pdf_{record_id}"] = pdf
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M")
    file_name = f"Safeguard_Report_{record_id or 'unsaved'}_{stamp}.pdf"
    c1, c2 = st.columns(2)
    with c1:
        st.download_button("Download report (PDF)", pdf, file_name=file_name,
                           mime="application/pdf", width="stretch",
                           icon=":material/download:",
                           key=f"{key_prefix}_dl_{record_id}",
                           on_click=store_user_report if record_id else None,
                           args=(user, analysis, f"Scan report #{record_id}", file_name)
                           if record_id else None)
    with c2:
        if record_id:
            with st.popover("Delete from my history", icon=":material/delete:",
                            width="stretch"):
                st.write("This permanently deletes the message, its result and any reports made "
                         "from it from the Safeguard database. It cannot be undone.")
                if st.button("Yes, erase permanently", type="primary",
                             key=f"{key_prefix}_erase_{record_id}"):
                    try:
                        ok = delete_user_analysis(record_id, user["id"])
                    except Exception as exc:
                        st.error(f"Could not erase ({type(exc).__name__}).")
                    else:
                        if ok:
                            st.session_state.pop("result", None)
                            st.session_state["erased_msg"] = "Message deleted from your history."
                            st.rerun()
                        st.error("That record was not found in your account.")
    msg = st.session_state.pop("report_saved_msg", None)
    if msg:
        st.toast(msg)


def show_result(result, saved_id, save_error, analysis=None, user=None):
    spam_p = result["spam_probability"]
    band = risk_band(result["label"], spam_p)
    result_card(band, analysis["message_text"] if analysis else "", spam_p)
    if result["known_tokens"] == 0:
        st.warning("None of the words in this message were seen during training, so this "
                   "result is only a rough guess.")
    if save_error:
        st.caption(f"This scan could not be saved to your history ({save_error}).")
    elif analysis and not analysis["id"]:
        st.caption("Not saved: you chose not to keep this message in your history.")

    if user and analysis:
        result_actions(user, analysis, result["top_terms"])
        mcmc_followup(user, analysis, band)
    st.button("Check another message", icon=":material/refresh:", on_click=clear_message,
              width="stretch", key="check_another")

    with st.expander("Why did Safeguard decide this?"):
        st.write(f"Safeguard's model (Naive Bayes) estimates a **{spam_p:.0%}** chance that this "
                 "is a scam. Messages from 50% are marked as likely scams; from 10% you see a "
                 "warning. These words in your message moved the score the most:")
        rows = [{"Word (after processing)": t, "Pushes toward": "Scam" if w > 0 else "Normal",
                 "Strength": round(abs(w), 3)} for t, w in result["top_terms"]]
        if rows:
            st.dataframe(rows, hide_index=True, width="stretch")
        else:
            st.write("None of the words were known to the model.")
        with st.popover("Show every processing step"):
            for name, text in result["steps"]:
                st.markdown(f"**{name}**")
                st.code(text or "(empty)", language=None, wrap_lines=True)
        st.caption(f"Model version: {current_model_version()}")


def run_scan(message, user, restore, mapping, save=True):
    model = load_model()
    result = model.predict(message, restore_characters=restore, map_emojis=mapping)
    saved_id, save_error = None, None
    prob = (result["spam_probability"] if result["label"] == "spam"
            else 1 - result["spam_probability"])
    if save:
        try:
            saved_id = save_analysis(message, result["label"], current_model_version(),
                                     normalized_text=result["processed"],
                                     model_probability=round(prob, 6), user_id=user["id"])
        except Exception as exc:  # database problems must not hide the verdict
            save_error = type(exc).__name__
    analysis = {"id": saved_id, "message_text": message,
                "normalized_text": result["processed"], "prediction": result["label"],
                "model_probability": round(prob, 6), "model_version": current_model_version(),
                "analyzed_at": datetime.now(timezone.utc).isoformat()}
    st.session_state["result"] = (message, result, saved_id, save_error, analysis)


def _empty_result():
    st.markdown(f"""
<div style="text-align:center;padding:2.2rem 1rem 1.6rem;color:#6B6383">
  <div style="display:inline-flex;width:72px;height:72px;border-radius:20px;background:#F1EAFE;
       color:#7C3AED;align-items:center;justify-content:center;margin-bottom:.9rem">{icon("message", 34)}</div>
  <div style="font-weight:700;color:#1E1035;font-size:1.05rem">Your result appears here</div>
  <div style="font-size:.9rem;margin-top:.25rem">Paste a message on the left and press Check message.</div>
</div>
<div style="display:flex;flex-direction:column;gap:.55rem;font-size:.86rem;color:#2C2342">
  <div><span class="sg-hist-badge" style="background:#FDECEC;color:#C0262D">Likely a scam</span>&nbsp; 50% chance or higher</div>
  <div><span class="sg-hist-badge" style="background:#FEF3E2;color:#B45309">Be careful</span>&nbsp; between 10% and 50%</div>
  <div><span class="sg-hist-badge" style="background:#E7F7EC;color:#15803D">Looks normal</span>&nbsp; below 10%</div>
</div>""", unsafe_allow_html=True)


def show_user_scanner(user, on_logout):
    inject_css()
    topbar("Check a message", user["display_name"], user["email"])
    erased = st.session_state.pop("erased_msg", None)
    if erased:
        st.toast(erased, icon=":material/delete:")

    first = (user["display_name"] or "there").split(" ")[0]
    hero(f"Hi {first} 👋 Got a strange message?",
         "Check it before you reply. Paste an SMS or WhatsApp message in Malay, English or "
         "both, and Safeguard tells you how likely it is to be a scam and what to do next.")

    left, right = st.columns([1, 1.08], gap="medium")
    with left:
        with st.container(border=True):
            card_head("Your message", "Malay, English or mixed")
            message = st.text_area("Your message", placeholder="Paste the message here…",
                                   height=190, key="message_text", label_visibility="collapsed")
            st.pills("No message to test? Try an example:", list(EXAMPLES), key="example_pill",
                     on_change=set_example)
            if "storage_ack" not in st.session_state:
                st.session_state["storage_ack"] = True
            st.checkbox("Save this message and its result to my history (you can delete it "
                        "anytime)", key="storage_ack")
            with st.expander("Emoji settings"):
                restore = st.toggle("Read emoji letters as normal letters (🅱️UY becomes BUY)",
                                    value=True, key="opt_restore")
                mapping = st.toggle("Turn picture emojis into words (📦 becomes parcel)",
                                    value=True, key="opt_map")
            if st.button("Check message", type="primary", icon=":material/shield:",
                         width="stretch"):
                if not message.strip():
                    st.session_state.pop("result", None)
                    st.warning("Paste a message first, then press Check message.")
                else:
                    with st.spinner("Checking…"):
                        run_scan(message, user, restore, mapping,
                                 save=bool(st.session_state.get("storage_ack")))

    with right:
        stored = st.session_state.get("result")
        if stored and stored[0] == message:
            show_result(*stored[1:], user=user)
        else:
            with st.container(border=True):
                card_head("Result")
                _empty_result()

    st.caption("Safeguard is a UiTM final-year project. Results are estimates and cannot prove "
               "that a message is safe. To report a scam, call the National Scam Response "
               "Centre at 997.")
