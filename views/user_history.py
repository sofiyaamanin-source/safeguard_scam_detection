"""Step 20: a user's own scan history, with delete and report download."""

import streamlit as st

from database import get_report_content, list_analyses, list_reports
from reports import row_band, spam_probability, to_myt
from views.ui import BAND_STYLE, card_head, history_item, inject_css, stat_cards, topbar
from views.user_scanner import result_actions

FILTERS = {"All": None, "Likely a scam": "suspicious", "Be careful": "uncertain",
           "Looks normal": "legitimate"}


def show_user_history(user, on_logout):
    inject_css()
    topbar("My history", user["display_name"], user["email"])
    erased = st.session_state.pop("erased_msg", None)
    if erased:
        st.toast(erased, icon=":material/delete:")

    try:
        rows = list_analyses(limit=500, user_id=user["id"])
    except Exception as exc:
        st.error(f"Your history could not be loaded ({type(exc).__name__}). Refresh the page "
                 "to try again.")
        return

    if not rows:
        stat_cards([(0, "Messages checked", "violet", "message"),
                    (0, "Likely a scam", "red", "alert"),
                    (0, "Be careful", "amber", "help"),
                    (0, "Looks normal", "green", "check")])
        st.info("You haven't checked any messages yet. Go to Check a message to start.")
        st.page_link(st.session_state["scan_page"], label="Check a message",
                     icon=":material/shield:")
        return

    counts = {b: sum(row_band(r) == b for r in rows) for b in BAND_STYLE}
    stat_cards([(len(rows), "Messages checked", "violet", "message"),
                (counts["suspicious"], "Likely a scam", "red", "alert"),
                (counts["uncertain"], "Be careful", "amber", "help"),
                (counts["legitimate"], "Looks normal", "green", "check")])
    card_head("Your messages", "Open one to download its report or delete it")
    choice = st.segmented_control(
        "Show", list(FILTERS), default="All", key="hist_filter",
        format_func=lambda k: k if k == "All" else f"{k} ({counts[FILTERS[k]]})")
    wanted = FILTERS.get(choice or "All")
    shown = [r for r in rows if wanted is None or row_band(r) == wanted]
    st.caption(f"{len(shown)} of {len(rows)} messages")

    for r in shown:
        band = row_band(r)
        p = spam_probability(r)
        with st.container(border=True):
            history_item(band, r["message_text"],
                         f"{p:.0%} scam chance, checked {to_myt(r['analyzed_at'])}")
            with st.expander("Open"):
                st.code(r["message_text"], language=None, wrap_lines=True)
                result_actions(user, r, key_prefix="hist")

    st.write("")
    with st.expander("Reports you downloaded before"):
        try:
            reports = list_reports(user_id=user["id"])
        except Exception as exc:
            st.error(f"Reports could not be loaded ({type(exc).__name__}).")
            return
        if not reports:
            st.write("Reports you download are kept here so you can get them again.")
            return
        chosen = st.selectbox("Report", reports, format_func=lambda x:
                              f"{x['title']} ({to_myt(x['created_at'])})")
        data = get_report_content(chosen["id"]) if chosen else None
        if data:
            st.download_button("Download again", data, file_name=chosen["file_name"],
                               mime=chosen["mime_type"], icon=":material/download:",
                               key="dl_saved_user_report")
