"""Admin page: model experiments (kept separate from the history logs)."""
import streamlit as st
import pandas as pd

from ml_model import MODEL_VERSION, load_metrics
from views.admin_common import admin_header, require_admin

COND_NAMES = {
    "C0_english_only": "C0 · English-only",
    "C1_bilingual_no_smote": "C1 · English+Malay (no SMOTE)",
    "C2_bilingual_smote": "C2 · English+Malay + SMOTE",
}


def pct(x):
    return f"{x * 100:.1f}%"


def results_table(step16):
    rows = []
    for cond, r in step16["results"].items():
        for test, m in r["tests"].items():
            rows.append({"Condition": COND_NAMES.get(cond, cond), "Test set": test, "n": m["n"],
                         "Accuracy": pct(m["accuracy"]), "Spam precision": pct(m["spam_precision"]),
                         "Spam recall": pct(m["spam_recall"]), "Spam F1": pct(m["spam_f1"]),
                         "Ham recall": pct(m["ham_recall"]),
                         "Confusion [[ham],[spam]]": str(m["confusion"])})
    return pd.DataFrame(rows)


def show_admin_experiments():
    require_admin()
    admin_header("Experiments", "Model C experiment results")
    metrics = load_metrics()
    s16, s17 = metrics.get("step16", {}), metrics.get("step17", {})

    exp1, exp2, exp3, hist_old = st.tabs([
        "Experiment 1 · Model C (corrected)", "Experiment 2 · SMOTE & languages",
        "Experiment 3 · Emoji", "Archived A–E results",
    ])

    with exp1:
        st.subheader("Corrected Model C — English + Malay training")
        st.caption("Training: 4,550 English (Mendeley + Kaggle) + 4,550 Malay translated from "
                   "independent IMC 2025 / NUS 2015 sources. Tests never used for training.")
        if s16:
            c1 = s16["results"]["C1_bilingual_no_smote"]["tests"]
            a, b, c = st.columns(3)
            a.metric("English test accuracy", pct(c1["English"]["accuracy"]),
                     help=f"Spam recall {pct(c1['English']['spam_recall'])}")
            b.metric("Malay test accuracy", pct(c1["Malay"]["accuracy"]),
                     help=f"Spam recall {pct(c1['Malay']['spam_recall'])}")
            c.metric("Mixed test accuracy", pct(c1["Mixed"]["accuracy"]),
                     help=f"Spam recall {pct(c1['Mixed']['spam_recall'])}")
            st.caption(f"Model chosen by 5-fold group cross-validation on training data: "
                       f"{COND_NAMES.get(s16['chosen_for_app'])}.")
        st.info("Malay and mixed tests are translated/constructed from public English sources, "
                "so they do not prove performance on naturally written Malay scams.")

    with exp2:
        st.subheader("No SMOTE vs SMOTE, per language")
        if s16:
            df = results_table(s16)
            st.dataframe(df, hide_index=True, width="stretch")
            chart = pd.DataFrame({
                COND_NAMES[c]: [s16["results"][c]["tests"][t]["spam_recall"] * 100
                                for t in ("English", "Malay", "Mixed")]
                for c in COND_NAMES}, index=["English", "Malay", "Mixed"])
            st.markdown("**Spam recall by test set (%)**")
            st.bar_chart(chart, y_label="Spam recall (%)")
            cv = s16["cv"]
            st.caption(f"Group CV spam-F1 on training: no SMOTE {cv['C1_bilingual_no_smote']['mean_spam_f1']:.3f}, "
                       f"SMOTE {cv['C2_bilingual_smote']['mean_spam_f1']:.3f}. SMOTE creates synthetic "
                       "TF-IDF feature vectors, not new readable messages.")

    with exp3:
        st.subheader("Emoji handling on corrected Model C")
        if s17:
            a = s17["A_character"]
            rows = []
            for test, d in a.items():
                for style in ("circled", "fullwidth", "emoji"):
                    rows.append({"Test": test, "Disguise style": style,
                                 "Original acc": pct(d["original"]["accuracy"]),
                                 "Disguised acc": pct(d[style]["disguised"]["accuracy"]),
                                 "Restored acc": pct(d[style]["restored"]["accuracy"]),
                                 "Disguised spam recall": pct(d[style]["disguised"]["spam_recall"]),
                                 "Restored spam recall": pct(d[style]["restored"]["spam_recall"])})
            st.markdown("**A. Emoji/Unicode look-alike letters (🅱️UY → BUY)**")
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
            b = s17["B_concept"]
            rows = []
            for test, d in b.items():
                for kind in ("decorative", "substitution"):
                    rows.append({"Test": test, "Type": kind, "n": d["original"]["n"],
                                 "Original acc": pct(d["original"]["accuracy"]),
                                 "Emoji dropped acc": pct(d[kind]["raw"]["accuracy"]),
                                 "Emoji→word acc": pct(d[kind]["mapped"]["accuracy"])})
            st.markdown("**B. Concept emojis (📦 → parcel)**")
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
            st.caption("Variants were constructed from held-out tests; small differences only.")

    with hist_old:
        st.subheader("Archived exploratory results (before the restart)")
        st.caption("Models A–E trained on the earlier constructed 6,000-message dataset, whose "
                   "source could not be verified. Kept for transparency, not used by the app.")
        st.dataframe(pd.DataFrame({
            "Evaluation": ["Synthetic 1,200 test", "60-message challenge", "Kaggle SMS 1,034 test",
                           "Financial scams 419"],
            "Model A": ["100%", "93.3%", "95.2%", "65.6%"],
            "Model B": ["100%", "83.3%", "96.2%", "69.9%"],
            "Model C": ["100%", "85.0%", "96.2%", "69.9%"]}), hide_index=True, width="stretch")

