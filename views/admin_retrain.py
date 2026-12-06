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

MYT = timezone(timedelta(hours=8))
TEMPLATE = ("message,label,language\n"
            "\"Tahniah! Anda terpilih untuk kerja sambilan RM300 sehari. WhatsApp 0123456789\",spam,malay\n"
            "\"Invest RM500 and get RM10,000 back in 6 hours. Join our Telegram now\",spam,english\n"
            "\"Jom study group esok pukul 3 kat library\",ham,malay\n")
SETS = ["English", "Malay", "Mixed", "New data (20% hold-out)"]


def _admin():
    return st.session_state.get("admin_username", "admin")


def _pct(v):
    return f"{v:.1%}"


# ----------------------------------------------------------------- tab 1

def tab_training_data():
    st.write("Add labelled messages that show new scam types (or normal messages the model "
             "gets wrong). They are stored in the database and used the next time you train.")

    up, manual, scans = st.tabs(["Upload a CSV file", "Type a message", "From users' scans"])
    with up:
        _upload_tab()
    with manual:
        _manual_tab()
    with scans:
        _scans_tab()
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
    st.divider()
    st.markdown("**Training data in the database**")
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
    st.write("Emoji rules run before the model reads a message. Add a rule when scammers "
             "start using a new emoji. Rules work immediately for every scan; retrain the "
             "model too if the word it maps to is new to the model.")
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
    st.markdown("**Rules added by administrators**")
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


def tab_train():
    n_new = len(list_training_rows())
    st.write(f"The new model learns from the original **9,100** Model C training messages plus "
             f"**{n_new:,}** message(s) added by administrators. It is tested on the original "
             "held-out test sets (never used for training) and on 20% of the new data, and "
             "compared with the model in use. Nothing changes for users until you deploy it.")
    if n_new == 0:
        st.info("Add some training data first (tab 1).")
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

    out = st.session_state.get("retrain_candidate")
    if not out:
        return
    st.subheader(f"Results for {out['version']}")
    st.caption(f"Training rows: {out['base_rows']:,} original + {out['new_rows']:,} new "
               f"({out['new_spam']} spam, {out['new_ham']} ham). Hold-out check: "
               f"{out['holdout_rows']} new messages kept aside.")
    for w in out["warnings"]:
        st.warning(w)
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
    st.write(f"Model in use: **{current_model_version()}**")
    rows = [{"Version": ORIGINAL_VERSION, "Created": "2026-11-24 (Step 16)", "By": "-",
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
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    st.caption("Recall = share of scam messages in each held-out test set that the model "
               "catches.")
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
    t1, t2, t3, t4 = st.tabs(["1. Add training data", "2. Emoji rules", "3. Train and compare",
                              "4. Model versions"])
    with t1:
        tab_training_data()
    with t2:
        tab_emoji_rules()
    with t3:
        tab_train()
    with t4:
        tab_versions()
