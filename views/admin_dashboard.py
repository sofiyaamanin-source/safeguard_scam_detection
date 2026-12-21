"""Admin page: dashboard + history logs (users and their message inputs).

Step 21: the PNG/JPEG history-log export was removed.

Experiments now live on their own page (views/admin_experiments.py) and
reports on views/admin_reports.py.
"""


import pandas as pd
import streamlit as st

from database import delete_analysis, list_analyses, list_users
from reports import BAND_LABEL, MYT, UNCERTAIN_FROM, row_band, spam_probability, to_myt
from views.admin_common import admin_header, require_admin
from views.ui import stat_cards, verdict_breakdown


def load_history_frame(limit=5000):
    rows = list_analyses(limit=limit)
    frame = pd.DataFrame(rows)
    if frame.empty:
        return rows, frame
    frame["time_myt"] = pd.to_datetime(frame["analyzed_at"], utc=True, format="mixed").dt.tz_convert(MYT)
    frame["user"] = frame["user_email"].fillna("(no account)")
    frame["spam_probability"] = [spam_probability(r) for r in rows]
    frame["band"] = [row_band(r) for r in rows]
    return rows, frame


def filter_controls(frame, key):
    """Shared filters for history logs and admin reports. Returns (mask, description)."""
    users = ["All users"] + sorted(frame["user"].unique())
    c1, c2, c3 = st.columns([2, 1, 2])
    user = c1.selectbox("User", users, key=f"{key}_user")
    verdict = c2.selectbox("Verdict", ["All", "Suspicious", "Uncertain", "Legitimate",
                                       "Not flagged (uncertain + legitimate)"],
                           key=f"{key}_verdict")
    first, last = frame["time_myt"].min().date(), frame["time_myt"].max().date()
    dates = c3.date_input("Date range (MYT)", (first, last), key=f"{key}_dates")
    text = st.text_input("Search message text", key=f"{key}_search")

    mask = pd.Series(True, index=frame.index)
    parts = []
    if user != "All users":
        mask &= frame["user"] == user
        parts.append(f"user = {user}")
    if verdict != "All":
        if verdict.startswith("Not flagged"):
            mask &= frame["prediction"] == "ham"
        else:
            mask &= frame["band"] == verdict.lower()
        parts.append(f"verdict = {verdict}")
    if isinstance(dates, (list, tuple)) and len(dates) == 2:
        day = frame["time_myt"].dt.date
        mask &= (day >= dates[0]) & (day <= dates[1])
        parts.append(f"dates {dates[0]} to {dates[1]}")
    if text.strip():
        mask &= frame["message_text"].str.contains(text.strip(), case=False, regex=False)
        parts.append(f'text contains "{text.strip()}"')
    return mask, ("; ".join(parts) if parts else "All users, all dates")


def show_admin_dashboard():
    require_admin()
    admin_header("History Logs", "Users and their message inputs")

    try:
        rows, frame = load_history_frame()
        users = list_users()
    except Exception as exc:
        st.error(f"Could not load records ({type(exc).__name__}). If you use Supabase, check "
                 "that the Step 19 migration SQL has been run.")
        return

    n_spam = int((frame["prediction"] == "spam").sum()) if not frame.empty else 0
    n_unc = int((frame["band"] == "uncertain").sum()) if not frame.empty else 0
    stat_cards([(len(users), "Registered users", "ink", "users"),
                (len(rows), "Messages checked", "violet", "message"),
                (n_spam, "Likely a scam", "red", "alert"),
                (n_unc, "Be careful", "amber", "help"),
                (len(rows) - n_spam - n_unc, "Looks normal", "green", "check")])

    logs_tab, users_tab = st.tabs(["History logs", "Registered users"])

    with users_tab:
        if users:
            st.dataframe(pd.DataFrame([{
                "User ID": u["id"], "Email": u["email"], "Name": u["display_name"],
                "Registered": to_myt(u["created_at"]), "Last login": to_myt(u["last_login_at"]),
                "Scans": int(u["scans"] or 0), "Suspicious": int(u["flagged_spam"] or 0)}
                for u in users]), hide_index=True, width="stretch")
        else:
            st.info("No users have registered yet.")

    with logs_tab:
        if frame.empty:
            st.info("There are no saved analyses yet. Run a scan as a user first.")
            return
        breakdown_slot = st.container()     # filled after filtering, shown above the filters
        mask, description = filter_controls(frame, "hist")
        view = frame[mask]
        if len(view):
            with breakdown_slot:
                verdict_breakdown(view["band"].value_counts().to_dict())
        st.caption(f"{len(view)} of {len(frame)} records · {description} · times in Malaysia time")
        table = pd.DataFrame({
            "ID": view["id"], "Time (MYT)": view["time_myt"].dt.strftime("%Y-%m-%d %H:%M"),
            "User": view["user"], "Name": view["user_name"].fillna("-"),
            "Verdict": view["band"].map({"suspicious": "🚨 Likely a scam", "uncertain": "⚠️ Be careful",
                                         "legitimate": "✅ Looks normal"}),
            "Spam probability": view["spam_probability"].map(
                lambda p: f"{p:.1%}" if pd.notna(p) else "-"),
            "Message input": view["message_text"]})
        st.dataframe(table, hide_index=True, width="stretch",
                     column_config={"Message input": st.column_config.TextColumn(width="large")})

        st.divider()
        st.markdown("**Delete an analysis record**")
        st.caption("Removes the message, its result and any user reports made from it.")
        chosen_id = st.selectbox("Record ID", list(view["id"]), key="hist_delete_id")
        sure = st.checkbox("I confirm I want to permanently delete this record")
        if st.button("Delete selected record", disabled=not sure):
            if delete_analysis(chosen_id):
                st.success("Record deleted.")
                st.rerun()
