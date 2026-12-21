"""Admin page: generate reports of users' results and browse every stored report."""

from datetime import datetime

import pandas as pd
import streamlit as st

from database import delete_report, get_report_content, list_reports, save_report
from reports import (BAND_LABEL, BAND_RGB, BANDS, MYT, admin_summary_pdf, analyse_rows,
                     key_findings, to_myt)
from views.ui import esc
from views.admin_common import admin_header, require_admin
from views.admin_dashboard import filter_controls, load_history_frame

CSS = """
<style>
.ra-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: .9rem;
  margin: .4rem 0 .9rem; }
.ra-card { background: #fff; border: 1px solid var(--sg-border); border-radius: 16px;
  padding: 1rem 1.1rem; }
.ra-t { font-weight: 700; color: var(--sg-ink); font-size: .95rem; margin-bottom: .15rem; }
.ra-s { color: var(--sg-muted); font-size: .8rem; margin-bottom: .6rem; }
.ra-row { display: grid; grid-template-columns: 120px 1fr 70px; gap: .6rem; align-items: center;
  font-size: .84rem; color: #3A3150; margin: .35rem 0; }
.ra-track { background: #F1EDF8; border-radius: 999px; height: 11px; overflow: hidden; }
.ra-fill { height: 100%; border-radius: 999px; }
.ra-v { font-weight: 700; color: var(--sg-ink); text-align: right; }
.ra-cols { display: flex; align-items: flex-end; justify-content: center; gap: 4px; height: 140px;
  border-bottom: 1px solid #E0D8F0; padding-top: 1rem; }
.ra-col { flex: 1; display: flex; flex-direction: column-reverse; align-items: stretch;
  position: relative; min-width: 6px; max-width: 46px; }
.ra-col span { display: block; }
.ra-col b { position: absolute; top: -1.1rem; left: 0; right: 0; text-align: center;
  font-size: .72rem; color: var(--sg-ink); }
.ra-labels { display: flex; justify-content: center; gap: 4px; font-size: .66rem; color: var(--sg-muted); margin-top: .25rem; }
.ra-labels span { flex: 1; text-align: center; min-width: 6px; max-width: 46px; overflow: hidden; white-space: nowrap; }
.ra-legend { display: flex; gap: .9rem; font-size: .76rem; color: #3A3150; margin-top: .5rem; flex-wrap: wrap; }
.ra-legend i { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: .3rem; }
.ra-find { background: #FBFAFE; border-left: 4px solid var(--sg-violet-dk); border-radius: 0 14px 14px 0;
  padding: .75rem 1rem; font-size: .9rem; color: #2C2342; margin-bottom: .9rem; }
.ra-find ul { margin: .2rem 0 0; padding-left: 1.1rem; }
</style>
"""


def _rgb(c):
    return "rgb(%d,%d,%d)" % c


def _bar_rows(items, total, fmt):
    big = max((v for _, v, _ in items), default=0) or 1
    return "".join(f'<div class="ra-row"><span>{esc(label)}</span><div class="ra-track">'
                   f'<div class="ra-fill" style="width:{v / big * 100:.1f}%;background:{c}"></div>'
                   f'</div><span class="ra-v">{fmt(v, total)}</span></div>' for label, v, c in items)


def _columns(labels, stacks):
    big = max((sum(v for v, _ in s) for s in stacks), default=0) or 1
    cols = ""
    for stack in stacks:
        total = sum(v for v, _ in stack)
        parts = "".join(f'<span style="height:{v / big * 120:.1f}px;background:{c}"></span>'
                        for v, c in stack if v)
        cols += f'<div class="ra-col">{parts}{f"<b>{total}</b>" if total else ""}</div>'
    labs = "".join(f"<span>{esc(l)}</span>" for l in labels)
    return f'<div class="ra-cols">{cols}</div><div class="ra-labels">{labs}</div>'


def analysis_preview(rows):
    """Charts of the selected scans, the same analysis that goes into the PDF report."""
    a = analyse_rows(rows)
    if not a["total"]:
        return
    findings = "".join(f"<li>{esc(t)}</li>" for t in key_findings(a))
    pct = lambda v, t: f"{v} ({v / t:.0%})" if t else str(v)
    results = _bar_rows([(BAND_LABEL[b], a["counts"].get(b, 0), _rgb(BAND_RGB[b])) for b in BANDS],
                        a["total"], pct)
    days = list(a["per_day"].items())[-31:]
    per_day = _columns([f"{d:%d/%m}" for d, _ in days],
                       [[(c.get(b, 0), _rgb(BAND_RGB[b])) for b in BANDS] for _, c in days])
    legend = "".join(f'<span><i style="background:{_rgb(BAND_RGB[b])}"></i>{BAND_LABEL[b]}</span>'
                     for b in BANDS)
    colours = (["legitimate"] + ["uncertain"] * 4 + ["suspicious"] * 5)
    sure = _columns([f"{i * 10}" for i in range(10)],
                    [[(n, _rgb(BAND_RGB[c]))] for n, c in zip(a["buckets"], colours)])
    words = _bar_rows([(w, n, "#7C3AED") for w, n in a["top_words"]], a["n_flagged"],
                      lambda v, t: f"{v} of {t}")
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown(f"""
<div class="ra-find"><b>Key findings</b><ul>{findings}</ul></div>
<div class="ra-grid">
  <div class="ra-card"><div class="ra-t">Results of the selected messages</div>
    <div class="ra-s">How Safeguard classified them</div>{results}</div>
  <div class="ra-card"><div class="ra-t">Messages checked per day</div>
    <div class="ra-s">Malaysia time{", last 31 days" if len(a["per_day"]) > 31 else ""}</div>
    {per_day}<div class="ra-legend">{legend}</div></div>
  <div class="ra-card"><div class="ra-t">How sure the model was</div>
    <div class="ra-s">Scam probability in 10% steps (0 = surely normal, 90 = 90–100%, surely a scam)</div>
    {sure}</div>
  <div class="ra-card"><div class="ra-t">Most common words in scam-flagged messages</div>
    <div class="ra-s">After processing (stemmed); links and phone numbers are counted too</div>
    {words or '<div class="ra-s">No scam-flagged messages in this selection.</div>'}</div>
</div>""", unsafe_allow_html=True)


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
        st.subheader("Generate an administrator report")
        st.caption("Choose which scans to include. The analysis below updates with your choice "
                   "and is included in the PDF together with the full scan log.")
        if frame.empty:
            st.info("No scans saved yet, so there is nothing to report.")
        else:
            mask, description = filter_controls(frame, "rep")
            ids = set(frame[mask]["id"])
            chosen = [r for r in rows if r["id"] in ids]
            analysis_preview(chosen)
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

    st.subheader("All reports stored in the database")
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
