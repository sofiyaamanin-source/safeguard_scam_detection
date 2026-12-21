"""Admin page: retrain the core model with new scam examples and emoji rules (Step 21)."""

from datetime import datetime, timedelta, timezone

import pandas as pd
import streamlit as st

from database import list_analyses
from database_ml import (add_emoji_mapping, add_training_rows, delete_emoji_mapping,
                         delete_training_dataset, list_emoji_mappings, list_model_versions,
                         list_training_datasets, list_training_rows, ml_tables_missing,
                         save_model_version, set_active_model)
from ml_model import (ORIGINAL_VERSION, current_model_version, load_model, reload_model)
from reports import to_myt
from views.admin_common import admin_header, require_admin
from views.ui import esc

MYT = timezone(timedelta(hours=8))
TEMPLATE = ("message,label,language\n"
            "\"Tahniah! Anda terpilih untuk kerja sambilan RM300 sehari. WhatsApp 0123456789\",spam,malay\n"
            "\"Invest RM500 and get RM10,000 back in 6 hours. Join our Telegram now\",spam,english\n"
            "\"Jom study group esok pukul 3 kat library\",ham,malay\n")
SETS = ["English", "Malay", "Mixed", "New data (20% hold-out)"]
SET_LABEL = {"English": "English test", "Malay": "Malay test", "Mixed": "Mixed-language test",
             "New data (20% hold-out)": "Your new data (20% kept aside)"}

CSS = """
<style>
.rt-steps { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: .7rem;
  margin: .2rem 0 1rem; }
.rt-step { display: flex; gap: .7rem; align-items: center; background: #fff; border-radius: 16px;
  border: 1px solid var(--sg-border); padding: .8rem .9rem; box-shadow: var(--sg-shadow); }
.rt-step b { display: block; color: var(--sg-ink); font-size: .9rem; }
.rt-step span { display: block; color: var(--sg-muted); font-size: .78rem; line-height: 1.35; }
.rt-n { flex: none; width: 32px; height: 32px; border-radius: 50%; display: flex; align-items: center;
  justify-content: center; font-weight: 800; background: #F1EDF8; color: #6B6383; }
.rt-step.done .rt-n { background: var(--sg-violet-dk); color: #fff; }
.rt-intro { background: #FBFAFE; border-left: 4px solid var(--sg-violet-dk); border-radius: 0 14px 14px 0;
  padding: .75rem 1rem; color: #2C2342; font-size: .92rem; line-height: 1.5; margin-bottom: .9rem; }
.rt-cmp { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: .8rem;
  margin: .5rem 0 1rem; }
.rt-card { background: #fff; border: 1px solid var(--sg-border); border-radius: 16px;
  padding: .9rem 1rem; box-shadow: var(--sg-shadow); }
.rt-card .t { font-weight: 700; color: var(--sg-ink); font-size: .9rem; margin-bottom: .45rem; }
.rt-line { display: flex; flex-wrap: wrap; justify-content: space-between; gap: .1rem .5rem;
  font-size: .86rem; color: #3A3150; margin: .45rem 0; align-items: baseline; }
.rt-line > span:first-child { flex-basis: 100%; color: #6B6383; font-size: .78rem; }
.rt-line b { color: var(--sg-ink); }
.rt-up { color: #15803D; font-weight: 700; font-size: .78rem; }
.rt-down { color: #C0262D; font-weight: 700; font-size: .78rem; }
.rt-same { color: #6B6383; font-size: .78rem; }
.rt-verdict { border-radius: 16px; padding: .9rem 1.1rem; margin: .4rem 0 1rem; font-size: .93rem;
  line-height: 1.5; }
.rt-verdict b { display: block; font-size: 1rem; margin-bottom: .15rem; }
.rt-ver { display: flex; justify-content: space-between; gap: 1rem; align-items: center; }
.rt-chips { display: flex; flex-wrap: wrap; gap: .4rem; margin-top: .3rem; }
.rt-chip { background: #F6F4FB; border-radius: 999px; padding: .2rem .7rem; font-size: .8rem;
  color: #3A3150; }
.rt-ver .badge { font-size: .72rem; font-weight: 700; padding: .2rem .6rem; border-radius: 999px;
  background: var(--sg-soft); color: var(--sg-violet-dk); }
</style>
"""


def _intro(text):
    st.markdown(f'<div class="rt-intro">{text}</div>', unsafe_allow_html=True)


def _admin():
    return st.session_state.get("admin_username", "admin")


def _pct(v):
    return f"{v:.1%}"


# ----------------------------------------------------------------- tab 1

def tab_training_data():
    _intro("<b>Step 1. Give the model new examples.</b> Add messages that show new scam types, "
           "or normal messages the model gets wrong. They are saved and used the next time you "
           "train (step 3). Choose how you want to add them:")
    ways = ["Upload a CSV file", "Type one message", "Pick from users' scans"]
    how = st.segmented_control("How to add", ways, default=ways[0], key="rt_how")
    with st.container(border=True):
        if how == ways[1]:
            _manual_tab()
        elif how == ways[2]:
            _scans_tab()
        else:
            _upload_tab()
    _datasets_table()


def _upload_tab():
    if True:
        st.caption("The file needs a **message** column and a **label** column (spam or ham). "
                   "A **language** column is optional. Up to 20,000 rows.")
        st.download_button("Download a template CSV", TEMPLATE, "safeguard_training_template.csv",
                           "text/csv", icon=":material/download:")
        file = st.file_uploader("CSV file", type=["csv"], key="rt_upload")
        if file is not None:
            from retrain import parse_upload
            try:
                frame = pd.read_csv(file, dtype=str, keep_default_na=False, encoding="utf-8-sig")
            except Exception as exc:
                st.error(f"The file could not be read as CSV ({type(exc).__name__}). Save it "
                         "as 'CSV UTF-8' and try again.")
                return
            rows, problems = parse_upload(frame)
            if rows:
                n_spam = sum(r["label"] == "spam" for r in rows)
                st.success(f"{len(rows):,} messages ready: {n_spam:,} spam, "
                           f"{len(rows) - n_spam:,} ham.")
                st.dataframe(pd.DataFrame(rows).head(20), hide_index=True, width="stretch")
            if problems:
                with st.expander(f"{len(problems)} row(s) need attention"):
                    st.write("\n".join(f"- {p}" for p in problems[:200]))
            name = st.text_input("Dataset name", file.name.rsplit(".", 1)[0], key="rt_ds_name")
            if st.button("Add to training data", type="primary", disabled=not rows,
                         key="rt_add_upload"):
                n = add_training_rows(rows, name.strip() or file.name, "upload", _admin())
                st.success(f"Added {n:,} messages as dataset '{name}'.")



def _manual_tab():
    if True:
        with st.form("rt_manual", clear_on_submit=True):
            msg = st.text_area("Message", height=110)
            c1, c2 = st.columns(2)
            label = c1.radio("Label", ["spam", "ham"], horizontal=True,
                             format_func=lambda x: "Scam (spam)" if x == "spam" else "Normal (ham)")
            lang = c2.selectbox("Language", ["malay", "english", "mixed"])
            ok = st.form_submit_button("Add message", type="primary")
        if ok:
            if msg.strip():
                add_training_rows([{"message": msg.strip(), "label": label, "language": lang}],
                                  "Manual entries", "manual", _admin())
                st.success("Message added to the training data.")
            else:
                st.warning("Type a message first.")



def _scans_tab():
    if True:
        st.caption("Pick real messages users have checked, set the correct label, and add them. "
                   "This is how a missed scam (for example a job offer scored as 'Uncertain') "
                   "can teach the next model.")
        try:
            used = {r["analysis_id"] for r in list_training_rows() if r["analysis_id"]}
            recent = [r for r in list_analyses(limit=300) if r["id"] not in used]
        except Exception as exc:
            st.error(f"Could not load scans ({type(exc).__name__}).")
            return
        if not recent:
            st.info("No user scans are waiting to be labelled.")
            return
        table = pd.DataFrame({
            "Add": False, "ID": [r["id"] for r in recent],
            "Message": [r["message_text"] for r in recent],
            "Model said": [r["prediction"] for r in recent],
            "Correct label": [r["prediction"] for r in recent],
        })
        edited = st.data_editor(
            table, hide_index=True, width="stretch", key="rt_scan_editor",
            disabled=["ID", "Message", "Model said"],
            column_config={"Add": st.column_config.CheckboxColumn(width="small"),
                           "Message": st.column_config.TextColumn(width="large"),
                           "Correct label": st.column_config.SelectboxColumn(
                               options=["spam", "ham"], required=True)})
        picked = edited[edited["Add"]]
        st.caption(f"{len(picked)} selected")
        if st.button("Add selected scans to training data", type="primary",
                     disabled=picked.empty, key="rt_add_scans"):
            rows = [{"message": m, "label": l, "analysis_id": int(i)}
                    for i, m, l in zip(picked["ID"], picked["Message"], picked["Correct label"])]
            name = f"User scans {datetime.now(MYT):%Y-%m-%d}"
            add_training_rows(rows, name, "user_scan", _admin())
            st.success(f"Added {len(rows)} scans to '{name}'.")
            st.rerun()


def _datasets_table():
    st.markdown("#### Training data saved so far")
    datasets = list_training_datasets()
    if not datasets:
        st.info("No new training data yet. The model is trained only on the original "
                "9,100-message Model C training set.")
        return
    st.dataframe(pd.DataFrame([{
        "Dataset": d["dataset_name"], "Source": d["source"], "Messages": d["rows_total"],
        "Spam": d["spam"], "Ham": d["ham"], "Added by": d["added_by"],
        "Last added": to_myt(d["added_at"])} for d in datasets]),
        hide_index=True, width="stretch")
    with st.popover("Remove a dataset", icon=":material/delete:"):
        name = st.selectbox("Dataset", [d["dataset_name"] for d in datasets], key="rt_del_ds")
        if st.button("Remove permanently", type="primary", key="rt_del_ds_btn"):
            n = delete_training_dataset(name)
            st.success(f"Removed {n} messages.")
            st.rerun()


# ----------------------------------------------------------------- tab 2

def tab_emoji_rules():
    import emoji_character_normalization as letters
    import emoji_concept_preprocessing as concepts
    _intro("<b>Step 2 (optional). Teach Safeguard a new emoji.</b> Emoji rules run before the "
           "model reads a message, e.g. 💸 → <i>money</i>, or 🅰️ → the letter <i>A</i>. "
           "New rules work immediately for every scan. If the word is new to the model, also "
           "retrain it (step 3).")
    with st.form("rt_emoji", clear_on_submit=True):
        c1, c2, c3 = st.columns([1, 1.6, 1.6])
        emoji = c1.text_input("Emoji", max_chars=8)
        kind = c2.radio("Type", ["concept", "letter"], horizontal=True,
                        format_func=lambda k: "Picture → word" if k == "concept"
                        else "Disguised letter")
        word = c3.text_input("Replace with", placeholder="e.g. money, or the letter B")
        ok = st.form_submit_button("Add rule", type="primary")
    if ok:
        emoji, word = emoji.strip(), word.strip().lower()
        if not emoji or not word:
            st.warning("Fill in both the emoji and its replacement.")
        elif kind == "letter" and not (len(word) == 1 and word.isalpha()):
            st.warning("A disguised-letter rule must be replaced by one letter (A–Z).")
        elif kind == "concept" and not all(w.isalpha() for w in word.split()):
            st.warning("Use letters only for the replacement word.")
        else:
            try:
                add_emoji_mapping(emoji, kind, word.upper() if kind == "letter" else word, _admin())
                reload_model()
                st.success(f"Rule added: {emoji} → {word}")
            except Exception as exc:
                st.error(f"Could not add the rule ({type(exc).__name__}). Is this emoji "
                         "already in the list?")

    custom = list_emoji_mappings()
    st.markdown("#### Rules added by administrators")
    if custom:
        st.dataframe(pd.DataFrame([{"ID": r["id"], "Emoji": r["emoji"],
                                    "Type": "Disguised letter" if r["kind"] == "letter"
                                    else "Picture → word", "Replacement": r["replacement"],
                                    "Added by": r["added_by"], "Added": to_myt(r["added_at"])}
                                   for r in custom]), hide_index=True, width="stretch")
        with st.popover("Remove a rule", icon=":material/delete:"):
            rid = st.selectbox("Rule", [r["id"] for r in custom], key="rt_del_emoji",
                               format_func=lambda i: next(f"{r['emoji']} → {r['replacement']}"
                                                          for r in custom if r["id"] == i))
            if st.button("Remove", type="primary", key="rt_del_emoji_btn"):
                delete_emoji_mapping(rid)
                reload_model()
                st.rerun()
    else:
        st.caption("None yet.")
    with st.expander("Built-in rules (from Step 17)"):
        st.write("Picture → word: " + ", ".join(f"{k} {v or '(removed)'}"
                                                for k, v in concepts.BUILT_IN_EMOJI_TO_WORD.items()))
        st.write("Disguised letters: " + ", ".join(f"{k} {v}"
                                                   for k, v in letters.BUILT_IN_EMOJI_LETTERS.items()))
        st.caption("Other styled letters (e.g. 𝐁𝐔𝐘, ＢＵＹ) are restored automatically by "
                   "Unicode NFKC normalisation.")


# ----------------------------------------------------------------- tab 3

def _results_table(results):
    rows = []
    for name in SETS:
        if name not in results:
            continue
        c, n = results[name]["current"], results[name]["candidate"]
        for metric, label in (("accuracy", "Accuracy"), ("spam_recall", "Scams caught (recall)"),
                              ("spam_precision", "Scam alerts that were right (precision)"),
                              ("spam_f1", "Spam F1")):
            delta = n[metric] - c[metric]
            rows.append({"Test set": f"{name} ({c['n']})", "Measure": label,
                         "Model in use": _pct(c[metric]), "New model": _pct(n[metric]),
                         "Change": f"{delta * 100:+.1f} pts"})
    return pd.DataFrame(rows)


def _change(new, old):
    d = (new - old) * 100
    if abs(d) < 0.05:
        return '<span class="rt-same">no change</span>'
    cls = "rt-up" if d > 0 else "rt-down"
    return f'<span class="{cls}">{"▲" if d > 0 else "▼"} {abs(d):.1f}</span>'


def _comparison(results):
    """Plain-language comparison: scams caught and false alarms, old vs new, per test set."""
    cards, worse, better = "", [], []
    for name in SETS:
        if name not in results:
            continue
        c, n = results[name]["current"], results[name]["candidate"]
        rec_d = n["spam_recall"] - c["spam_recall"]
        prec_d = n["spam_precision"] - c["spam_precision"]
        if rec_d < -0.02 or prec_d < -0.02:
            worse.append(SET_LABEL[name])
        elif rec_d > 0.005 or prec_d > 0.005:
            better.append(SET_LABEL[name])
        cards += (f'<div class="rt-card"><div class="t">{SET_LABEL[name]} '
                  f'<span style="color:#6B6383;font-weight:500">({c["n"]} messages)</span></div>'
                  f'<div class="rt-line"><span>Scams caught</span><span>{_pct(c["spam_recall"])} → '
                  f'<b>{_pct(n["spam_recall"])}</b></span>{_change(n["spam_recall"], c["spam_recall"])}</div>'
                  f'<div class="rt-line"><span>Scam alerts that were right</span><span>'
                  f'{_pct(c["spam_precision"])} → <b>{_pct(n["spam_precision"])}</b></span>'
                  f'{_change(n["spam_precision"], c["spam_precision"])}</div>'
                  f'<div class="rt-line"><span>Correct overall</span><span>{_pct(c["accuracy"])} → '
                  f'<b>{_pct(n["accuracy"])}</b></span>{_change(n["accuracy"], c["accuracy"])}</div></div>')
    if worse:
        verdict = ("#FDF1F2", "#C0262D", "Check carefully before deploying",
                   f"The new model is noticeably worse on: {', '.join(worse)}. Look at the "
                   "messages you added for wrong labels before deploying.")
    elif better:
        verdict = ("#EEF9F1", "#15803D", "The new model looks better",
                   f"It improved on: {', '.join(better)}, and is not worse anywhere else.")
    else:
        verdict = ("#F6F4FB", "#4C2A8C", "About the same as the model in use",
                   "The new data made little difference. Deploying it is safe but optional.")
    bg, fg, title, text = verdict
    st.markdown(f'<div class="rt-verdict" style="background:{bg}"><b style="color:{fg}">{title}'
                f'</b>{esc(text)}</div><div class="rt-cmp">{cards}</div>'
                f'<div style="color:#6B6383;font-size:.8rem;margin-top:-.4rem">Model in use → new '
                f'model. ▲ better, ▼ worse (percentage points).</div>', unsafe_allow_html=True)


def tab_train():
    n_new = len(list_training_rows())
    _intro(f"<b>Step 3. Train a new model and compare it.</b> The new model learns from the "
           f"original 9,100 messages plus your <b>{n_new:,}</b> new message"
           f"{'' if n_new == 1 else 's'}. Safeguard then tests the new model and the model in use "
           f"on the same messages, so you can see which is better. <b>Nothing changes for users "
           f"until you deploy it.</b>")
    if n_new == 0:
        st.info("Add some training data first (step 1).")
        return
    if st.button("Train and compare", type="primary", icon=":material/model_training:"):
        from retrain import model_as_dict, run_retraining
        model = load_model()
        with st.status("Retraining…", expanded=True) as status:
            try:
                out = run_retraining(
                    list_training_rows(), lambda m: model.preprocess(m)[0], model_as_dict(model),
                    progress=st.write)
            except ValueError as exc:
                status.update(label="Nothing to train", state="error")
                st.error(str(exc))
                return
            status.update(label="Done", state="complete", expanded=False)
        st.session_state["retrain_candidate"] = out
        st.rerun()          # refresh the step strip at the top ("Results ready to review")

    out = st.session_state.get("retrain_candidate")
    if not out:
        return
    st.markdown(f"#### Results for {out['version']}")
    st.caption(f"Trained on {out['base_rows']:,} original + {out['new_rows']:,} new messages "
               f"({out['new_spam']} scam, {out['new_ham']} normal). {out['holdout_rows']} new "
               f"messages were kept aside for testing.")
    for w in out["warnings"]:
        st.warning(w)
    _comparison(out["results"])
    with st.expander("Technical details (accuracy, precision, recall, F1)"):
        table = _results_table(out["results"])
        st.dataframe(table, hide_index=True, width="stretch", height=36 * (len(table) + 1) + 4)
    if out["examples"]:
        with st.expander("Hold-out messages: scam probability before and after"):
            st.dataframe(pd.DataFrame(out["examples"]).rename(columns={
                "message": "Message", "label": "Correct label",
                "current_spam_p": "Model in use", "new_spam_p": "New model"}),
                hide_index=True, width="stretch")
    st.caption("The deployed model is trained on 100% of the new data (the hold-out is only "
               "used for this comparison).")
    notes = st.text_input("Notes for this version", placeholder="e.g. added 120 job-scam examples")
    sure = st.checkbox("I have reviewed the results and want users to get this model")
    c1, c2 = st.columns(2)
    if c1.button("Deploy new model", type="primary", disabled=not sure, width="stretch"):
        try:
            vid = save_model_version(out["version"], _admin(), notes, out["base_rows"],
                                     out["new_rows"], out["results"], out["model"])
            set_active_model(vid)
        except Exception as exc:
            st.error(f"Could not save the model ({type(exc).__name__}). Has the Step 21 "
                     "migration been run?")
            return
        reload_model()
        st.session_state.pop("retrain_candidate", None)
        st.success(f"{out['version']} is now the model in use.")
        st.rerun()
    if c2.button("Save without deploying", width="stretch"):
        save_model_version(out["version"], _admin(), notes, out["base_rows"], out["new_rows"],
                           out["results"], out["model"])
        st.session_state.pop("retrain_candidate", None)
        st.success("Saved. You can deploy it later from Model versions.")
        st.rerun()


# ----------------------------------------------------------------- tab 4

def tab_versions():
    versions = list_model_versions()
    active = next((v for v in versions if v["is_active"]), None)
    _intro(f"<b>Step 4. Model versions.</b> Every trained model is kept here. The model in use "
           f"is <b>{esc(current_model_version())}</b>. If a new version causes problems, switch "
           f"back to an earlier one below. The change applies to the next scan.")
    rows = [{"Version": ORIGINAL_VERSION, "Created": "2026-11-24 (Step 16)", "By": "developer",
             "New rows": 0, "English recall": "84.4%", "Malay recall": "96.0%",
             "Mixed recall": "98.5%", "In use": "✅" if active is None else "", "Notes":
             "Original Model C (C1, no SMOTE)"}]
    for v in versions:
        m = v["metrics"]
        rows.append({"Version": v["version"], "Created": to_myt(v["created_at"]),
                     "By": v["created_by"], "New rows": v["new_rows"],
                     **{f"{s} recall": _pct(m[s]["candidate"]["spam_recall"])
                        for s in ("English", "Malay", "Mixed")},
                     "In use": "✅" if v["is_active"] else "", "Notes": v["notes"] or ""})
    cards = ""
    for r in reversed(rows):           # newest first
        chips = "".join(f'<span class="rt-chip">{lang}: <b>{r[f"{lang} recall"]}</b></span>'
                        for lang in ("English", "Malay", "Mixed"))
        badge = '<span class="badge">In use</span>' if r["In use"] else ""
        cards += (f'<div class="rt-card" style="margin-bottom:.7rem{";border:2px solid #7C3AED" if r["In use"] else ""}">'
                  f'<div class="rt-ver"><div><b style="color:#1E1035">{esc(r["Version"])}</b>'
                  f'<div style="color:#6B6383;font-size:.8rem">{esc(r["Created"])} · by '
                  f'{esc(str(r["By"]))} · {r["New rows"]} new messages'
                  f'{" · " + esc(r["Notes"]) if r["Notes"] else ""}</div></div>{badge}</div>'
                  f'<div style="margin-top:.55rem;font-size:.78rem;color:#6B6383">Scams caught '
                  f'in each test</div><div class="rt-chips">{chips}</div></div>')
    st.markdown(cards, unsafe_allow_html=True)
    st.markdown("#### Switch the model in use")
    choices = [None] + [v["id"] for v in versions]
    pick = st.selectbox("Switch to version", choices, key="rt_switch",
                        format_func=lambda i: ORIGINAL_VERSION + " (original)" if i is None
                        else next(v["version"] for v in versions if v["id"] == i))
    if st.button("Use this version", key="rt_switch_btn"):
        set_active_model(pick)
        reload_model()
        st.success("Done. New scans now use this version.")
        st.rerun()


def show_admin_retrain():
    require_admin()
    admin_header("Retrain model", "Teach the model new scam types and emojis")
    try:
        missing = ml_tables_missing()
    except Exception:
        missing = []
    if missing:
        st.error("The database is missing: " + ", ".join(missing) + ". Run "
                 "Safeguard_Supabase_Migration_Step21_Retraining.sql in Supabase › SQL Editor, "
                 "then refresh.")
        return
    st.markdown(CSS, unsafe_allow_html=True)
    n_new = len(list_training_rows())
    n_rules = len(list_emoji_mappings())
    ready = st.session_state.get("retrain_candidate")
    steps = [
        ("1", "Add training data", f"{n_new:,} new message{'' if n_new == 1 else 's'} waiting",
         n_new > 0),
        ("2", "Emoji rules", f"{n_rules} custom rule{'' if n_rules == 1 else 's'} (optional)",
         n_rules > 0),
        ("3", "Train and compare", "Results ready to review" if ready else
         ("Ready to train" if n_new else "Add data first"), bool(ready)),
        ("4", "Model versions", "Choose which model users get", True),
    ]
    st.markdown('<div class="rt-steps">' + "".join(
        f'<div class="rt-step{" done" if done else ""}"><div class="rt-n">{n}</div>'
        f'<div><b>{t}</b><span>{esc(d)}</span></div></div>' for n, t, d, done in steps)
        + '</div>', unsafe_allow_html=True)

    labels = [f"{n}. {t}" for n, t, _, _ in steps]
    if st.session_state.get("rt_step") not in labels:
        st.session_state["rt_step"] = labels[0]
    choice = st.segmented_control("Step", labels, key="rt_step",
                                  label_visibility="collapsed") or labels[0]
    st.write("")
    if choice == labels[0]:
        tab_training_data()
    elif choice == labels[1]:
        tab_emoji_rules()
    elif choice == labels[2]:
        tab_train()
    else:
        tab_versions()
