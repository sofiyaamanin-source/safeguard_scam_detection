"""Admin page: generate reports of users' results and browse every stored report."""

from datetime import datetime

import pandas as pd
import streamlit as st

from database import delete_report, get_report_content, list_reports, save_report
from reports import MYT, admin_summary_pdf, to_myt
from views.admin_common import admin_header, require_admin
from views.admin_dashboard import filter_controls, load_history_frame

TYPE_NAMES = {"user_result": "User scan report", "admin_summary": "Admin report",
              "history_log_image": "History log image"}


def show_admin_reports():
    require_admin()
    admin_header("Reports", "Generate and store reports of users' results")
    admin_name = st.session_state.get("admin_username", "admin")

    try:
        rows, frame = load_history_frame()
    except Exception as exc:
        st.error(f"Could not load records ({type(exc).__name__}).")
        return

    with st.container(border=True):
        st.subheader("📝 Generate an administrator report")
        if frame.empty:
            st.info("No scans saved yet, so there is nothing to report.")
        else:
            mask, description = filter_controls(frame, "rep")
            ids = set(frame[mask]["id"])
            chosen = [r for r in rows if r["id"] in ids]
            include = st.checkbox("Include the full message text in the report", value=True,
                                  key="rep_include")
            title = st.text_input("Report title", "Users' scan results report", key="rep_title")
            st.caption(f"{len(chosen)} scans will be included · {description}")
            if st.button("Generate report (PDF)", type="primary", disabled=not chosen):
                pdf = admin_summary_pdf(chosen, admin_name, description, include_messages=include)
                stamp = datetime.now(MYT).strftime("%Y%m%d-%H%M")
                name = f"Safeguard_Admin_Report_{stamp}.pdf"
                n_spam = sum(r["prediction"] == "spam" for r in chosen)
                try:
                    rid = save_report("admin_summary", "admin", admin_name, title.strip() or name,
                                      name, "application/pdf", pdf,
                                      summary=f"{len(chosen)} scans, {n_spam} suspicious; "
                                              f"{description}")
                    note = f"Report saved in the database as #{rid}."
                except Exception as exc:
                    note = f"Could not save to the database ({type(exc).__name__})."
                st.session_state["admin_report"] = (pdf, name, note)
            made = st.session_state.get("admin_report")
            if made:
                pdf, name, note = made
                st.success(note)
                st.download_button(f"⬇️ Download {name}", pdf, file_name=name,
                                   mime="application/pdf", type="primary")

    st.subheader("🗄️ All reports stored in the database")
    try:
        stored = list_reports()
    except Exception as exc:
        st.error(f"Could not load reports ({type(exc).__name__}).")
        return
    if not stored:
        st.info("No reports yet. User downloads, admin reports and history-log images "
                "all appear here.")
        return
    kind = st.selectbox("Type", ["All"] + list(TYPE_NAMES.values()), key="rep_kind")
    shown = [r for r in stored if kind == "All" or TYPE_NAMES.get(r["report_type"]) == kind]
    st.dataframe(pd.DataFrame([{
        "ID": r["id"], "Created (MYT)": to_myt(r["created_at"]),
        "Type": TYPE_NAMES.get(r["report_type"], r["report_type"]),
        "Created by": f"{r['created_by_role']}: {r['created_by_name']}",
        "Title": r["title"], "Details": r["summary"] or "", "File": r["file_name"]}
        for r in shown]), hide_index=True, width="stretch")
    if not shown:
        return
    pick = st.selectbox("Select a report", shown, key="rep_pick",
                        format_func=lambda r: f"#{r['id']} · {r['title']} · {r['file_name']}")
    data = get_report_content(pick["id"])
    c1, c2 = st.columns(2)
    if data:
        c1.download_button("Download selected report", data, file_name=pick["file_name"],
                           mime=pick["mime_type"], key="rep_dl_stored")
    with c2.popover("Delete selected report"):
        st.write(f"Permanently delete report #{pick['id']} from the database?")
        if st.button("Yes, delete", type="primary", key="rep_del"):
            delete_report(pick["id"])
            st.rerun()
    if data and pick["mime_type"].startswith("image/"):
        st.image(data, caption=pick["file_name"])
