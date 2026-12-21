"""Step 22: "Report to MCMC?" follow-up after a suspicious result (SIMULATION).

Flow: suspicious result -> a prompt slides in at the right -> user agrees ->
a Gmail-style compose panel opens at the bottom right with a ready-written
complaint to MCMC and the Safeguard PDF report already attached -> the user
checks it and presses Send themselves.

Nothing is e-mailed. "Send" only records a simulated submission (with a
reference number) in the reports table. The address and the details MCMC asks
for (sender number, when/where received, screenshot) follow MCMC's public
complaint guidance (aduan.mcmc.gov.my, aduanskmm@mcmc.gov.my).
"""

import html
from datetime import datetime, timedelta, timezone

import streamlit as st

from database import save_report
from reports import spam_probability, to_myt, user_result_pdf

MCMC_EMAIL = "aduanskmm@mcmc.gov.my"
CHANNELS = ["SMS", "WhatsApp", "Telegram", "Messenger", "E-mail", "Other"]
REQUIRED = [("mcmc_subject", "the subject"), ("mcmc_sender", "the sender's number"),
            ("mcmc_where", "how you received it"), ("mcmc_when", "when you received it"),
            ("mcmc_body", "the message")]
MYT = timezone(timedelta(hours=8))

CSS = """
<style>
.st-key-mcmc_prompt, .st-key-mcmc_compose {
  position: fixed; right: 24px; z-index: 999990; background: #FFFFFF;
  box-shadow: 0 12px 36px rgba(30, 16, 53, .26); border: 1px solid #E6E0F2;
}
/* The question card is kept short and sits beside the page title and banner,
   so it never covers the result card below it. */
.st-key-mcmc_prompt { top: 142px; width: min(330px, 92vw); border-radius: 16px;
  padding: .85rem 1rem .85rem; border-left: 6px solid #C0262D; gap: .5rem; }
.st-key-mcmc_prompt > div { flex-shrink: 0; }
.st-key-mcmc_compose { bottom: 0; width: min(470px, 96vw); max-height: 88vh;
  overflow-y: auto; border-radius: 14px 14px 0 0; padding: 0 1rem .9rem; gap: .55rem; }
/* Children must keep their natural height so the panel scrolls instead of squashing. */
.st-key-mcmc_compose > div { flex-shrink: 0; }
.st-key-mcmc_head { background: #1E1035; margin: 0 -1rem; padding: .35rem .5rem .35rem 1rem;
  border-radius: 14px 14px 0 0; align-items: center; position: sticky; top: 0; z-index: 2;
  width: calc(100% + 2rem) !important; max-width: none !important; }
.st-key-mcmc_head p { color: #FFFFFF; font-weight: 700; font-size: .95rem; margin: 0; }
.st-key-mcmc_head button { background: transparent; border: none; color: #FFFFFF; }
.st-key-mcmc_head button:hover { background: rgba(255,255,255,.12); color: #FFFFFF; }
.sg-sim { background: #FEF3E2; color: #7A3E06; border-radius: 8px; padding: .35rem .6rem;
  font-size: .8rem; margin-bottom: .35rem; }
.sg-attach { display: flex; flex-wrap: wrap; gap: .5rem; align-items: center; border: 1px solid #E6E0F2;
  background: #F7F5FC; border-radius: 8px; padding: .4rem .7rem; font-size: .85rem; color: #1E1035; }
.sg-attach b { color: #C0262D; }
@media (prefers-reduced-motion: no-preference) {
  .st-key-mcmc_prompt { animation: sg-in-right .35s ease-out both; }
  .st-key-mcmc_compose { animation: sg-in-up .3s ease-out both; }
  @keyframes sg-in-right { from { transform: translateX(110%); } }
  @keyframes sg-in-up { from { transform: translateY(100%); } }
}
@media (max-width: 640px) { .st-key-mcmc_prompt, .st-key-mcmc_compose { right: 2vw; } }
</style>
"""



def _state():
    return st.session_state.setdefault("mcmc", {})


def reset_mcmc():
    st.session_state.pop("mcmc", None)
    for k in ("mcmc_body", "mcmc_sender", "mcmc_when", "mcmc_where", "mcmc_subject"):
        st.session_state.pop(k, None)


def _body(user, analysis):
    s = st.session_state
    p = spam_probability(analysis)
    return (
        "Kepada Pegawai Aduan MCMC / To the MCMC Complaints Officer,\n\n"
        "I would like to report a suspected scam message that I received.\n\n"
        f"Sender's number / ID: {s.get('mcmc_sender') or '[sender phone number or sender ID]'}\n"
        f"Date and time received: {s.get('mcmc_when') or '[date and time]'}\n"
        f"Received through: {s.get('mcmc_where') or '[how you received it]'}\n"
        f"My phone number: [your phone number]\n\n"
        "Message content:\n"
        f"\"{analysis['message_text']}\"\n\n"
        f"The Safeguard scam checker rated this message as likely a scam "
        f"({p:.0%} scam probability, checked {to_myt(analysis.get('analyzed_at'))}). "
        "The Safeguard report is attached. I will also attach a screenshot of the message.\n\n"
        "Thank you.\n\n"
        f"{user['display_name']}\n{user['email']}"
    )


def _rebuild(user, analysis):
    st.session_state["mcmc_body"] = _body(user, analysis)


def _prompt():
    with st.container(key="mcmc_prompt"):
        st.markdown("**Report this scam to MCMC?**")
        st.caption("We'll prepare the e-mail with your Safeguard report attached. "
                   "You check it and press Send.")
        c1, c2 = st.columns(2)
        if c1.button("Yes, report", type="primary", key="mcmc_yes", width="stretch"):
            _state()["stage"] = "compose"
            st.rerun()
        if c2.button("Not now", key="mcmc_no", width="stretch"):
            _state()["stage"] = "dismissed"
            st.rerun()


def _compose(user, analysis):
    record = analysis.get("id") or "unsaved"
    pdf = user_result_pdf(user, analysis)
    file_name = f"Safeguard_Report_{record}.pdf"
    if "mcmc_body" not in st.session_state:
        st.session_state["mcmc_subject"] = "Aduan mesej penipuan / Scam message report"
        _rebuild(user, analysis)

    with st.container(key="mcmc_compose"):
        with st.container(key="mcmc_head", horizontal=True, vertical_alignment="center",
                          horizontal_alignment="distribute"):
            st.markdown("New message: report to MCMC")
            close = st.button("", icon=":material/close:", key="mcmc_close", help="Close")
        if close:
            _state()["stage"] = "dismissed"
            st.rerun()
        st.markdown('<div class="sg-sim">Simulation for this prototype: pressing Send does not '
                    'e-mail anyone. It records a practice submission.</div>',
                    unsafe_allow_html=True)
        st.text_input("To", MCMC_EMAIL, disabled=True, key="mcmc_to")
        st.text_input("Subject", key="mcmc_subject")
        c1, c2 = st.columns(2)
        c1.text_input("Sender's number *", key="mcmc_sender", placeholder="e.g. 011-2345 6789",
                      on_change=_rebuild, args=(user, analysis))
        c2.selectbox("Received through *", CHANNELS, index=None, placeholder="Choose…",
                     key="mcmc_where", on_change=_rebuild, args=(user, analysis))
        st.text_input("When did you receive it? *", key="mcmc_when",
                      placeholder="e.g. 29 Nov 2026, 10:15 am",
                      on_change=_rebuild, args=(user, analysis))
        st.text_area("Message", key="mcmc_body", height=230)

        st.markdown(f'<div class="sg-attach">📎 <span><b>PDF</b> {file_name}</span>'
                    f'<span style="color:#5C6B85">attached automatically</span></div>',
                    unsafe_allow_html=True)
        st.download_button("Download a copy of the report", pdf, file_name=file_name,
                           mime="application/pdf", icon=":material/download:",
                           key="mcmc_dl", width="stretch")
        st.caption("Fields marked with * are required.")
        if st.button("Send", type="primary", icon=":material/send:", key="mcmc_send"):
            missing = [name for key, name in REQUIRED
                       if not str(st.session_state.get(key) or "").strip()]
            if missing:
                st.error("Fill in " + ", ".join(missing) + " before sending.")
                return
            ref = f"SG-MCMC-{datetime.now(MYT):%Y%m%d-%H%M%S}"
            try:
                save_report("user_result", "user", user["email"],
                            f"MCMC report (simulated) {ref}", file_name, "application/pdf", pdf,
                            summary=f"Simulated submission to {MCMC_EMAIL}. Subject: "
                                    f"{st.session_state['mcmc_subject']}. Sender number: "
                                    f"{st.session_state.get('mcmc_sender') or '-'}.",
                            user_id=user["id"],
                            analysis_id=analysis["id"] if analysis.get("id") else None)
            except Exception:
                pass                       # the simulation must not fail because of the DB
            _state().update(stage="sent", ref=ref)
            st.rerun()


def _sent():
    with st.container(key="mcmc_prompt"):
        st.markdown("**Report sent (simulation)** ✅")
        st.caption(f"Reference {_state().get('ref')}. Saved to your reports; no real "
                   "e-mail was sent.")
        if st.button("Close", key="mcmc_done", width="stretch"):
            _state()["stage"] = "closed"
            st.rerun()


def mcmc_followup(user, analysis, band):
    """Call after a result is shown. Only suspicious results get the prompt."""
    if band != "suspicious" or not user or not analysis:
        return
    state = _state()
    sig = analysis.get("analyzed_at")
    if state.get("sig") != sig:            # a new scan -> start again
        reset_mcmc()
        state = _state()
        state.update(sig=sig, stage="ask")
    st.markdown(CSS, unsafe_allow_html=True)
    stage = state.get("stage")
    if stage == "ask":
        _prompt()
    elif stage == "compose":
        _compose(user, analysis)
    elif stage == "sent":
        _sent()
    elif stage in ("dismissed", "closed"):
        if st.button("Report this scam to MCMC", icon=":material/flag:", key="mcmc_reopen",
                     width="stretch"):
            state["stage"] = "compose"
            st.rerun()
