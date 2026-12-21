"""Admin page: experiment results, written so that someone without a computing
background can follow them. Each experiment opens with the question it answers
and a short answer, then shows the evidence as pictures, with the full numbers
kept in a "Technical details" section underneath."""

import pandas as pd
import streamlit as st

from ml_model import load_metrics
from views.admin_common import admin_header, require_admin

COND = {
    "C0_english_only": ("English only", "#A39BBC"),
    "C1_bilingual_no_smote": ("English + Malay", "#7C3AED"),
    "C2_bilingual_smote": ("English + Malay + SMOTE", "#0E9F8E"),
}
TESTS = ("English", "Malay", "Mixed")
TEST_LABEL = {"English": "English", "Malay": "Malay", "Mixed": "Mixed Malay-English"}

CSS = """
<style>
.ex-q { background: linear-gradient(120deg, #F4EEFF, #FFFFFF); border: 1px solid var(--sg-border);
  border-radius: 20px; padding: 1.2rem 1.4rem; margin: .4rem 0 1.1rem; }
.ex-q .q { font-size: .8rem; font-weight: 700; color: var(--sg-violet-dk); letter-spacing: .02em; }
.ex-q h3 { margin: .15rem 0 .45rem; padding: 0; font-size: 1.35rem; color: var(--sg-ink); }
.ex-q p { margin: 0; color: #3A3150; font-size: .98rem; line-height: 1.55; }
.ex-q p b { color: var(--sg-ink); }
.ex-h { font-weight: 800; color: var(--sg-ink); font-size: 1.05rem; margin: 1.2rem 0 .15rem; }
.ex-sub { color: var(--sg-muted); font-size: .88rem; margin-bottom: .7rem; }
.ex-tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: .8rem; }
.ex-tile { background: #fff; border: 1px solid var(--sg-border); border-radius: 18px;
  padding: 1rem 1.15rem; box-shadow: var(--sg-shadow); }
.ex-tile .v { font-size: 1.75rem; font-weight: 800; line-height: 1.05; }
.ex-tile .l { font-weight: 700; color: var(--sg-ink); font-size: .9rem; margin-top: .3rem; }
.ex-tile .d { color: var(--sg-muted); font-size: .8rem; margin-top: .15rem; line-height: 1.4; }
.ex-card { background: #fff; border: 1px solid var(--sg-border); border-radius: 18px;
  padding: 1.1rem 1.3rem; box-shadow: var(--sg-shadow); margin-bottom: .9rem; }
.ex-dots { display: grid; grid-template-columns: repeat(24, 1fr); gap: 4px; max-width: 520px; }
.ex-dot { aspect-ratio: 1; border-radius: 50%; }
.ex-legend { display: flex; flex-wrap: wrap; gap: 1rem; font-size: .84rem; color: #3A3150;
  margin-top: .7rem; }
.ex-legend i { display: inline-block; width: 11px; height: 11px; border-radius: 50%;
  margin-right: .35rem; vertical-align: -1px; }
.ex-group { margin: .2rem 0 1rem; }
.ex-group-t { font-weight: 700; color: var(--sg-ink); font-size: .92rem; margin-bottom: .35rem; }
.ex-bar { display: grid; grid-template-columns: 190px 1fr 64px; gap: .7rem; align-items: center;
  margin: .3rem 0; font-size: .86rem; color: #3A3150; }
.ex-track { background: #F1EDF8; border-radius: 999px; height: 14px; overflow: hidden; }
.ex-fill { height: 100%; border-radius: 999px; }
.ex-val { font-weight: 800; color: var(--sg-ink); text-align: right; }
.ex-mean { background: #FBFAFE; border-left: 4px solid var(--sg-violet-dk); border-radius: 0 14px 14px 0;
  padding: .85rem 1.1rem; color: #2C2342; font-size: .93rem; line-height: 1.55; margin: .4rem 0 1rem; }
.ex-mean b { color: var(--sg-ink); }
.ex-vs { display: grid; grid-template-columns: 1fr 1fr; gap: .9rem; }
.ex-pick { border: 2px solid var(--sg-violet-dk); position: relative; }
.ex-pick::after { content: 'Used in the app'; position: absolute; top: -11px; right: 14px;
  background: var(--sg-violet-dk); color: #fff; font-size: .72rem; font-weight: 700;
  padding: .15rem .6rem; border-radius: 999px; }
.ex-mini { display: grid; grid-template-columns: 1fr auto; gap: .2rem .8rem; font-size: .88rem;
  color: #3A3150; margin-top: .5rem; }
.ex-mini b { color: var(--sg-ink); text-align: right; }
.ex-demo { display: flex; flex-wrap: wrap; align-items: center; gap: .6rem; font-size: .95rem; }
.ex-chip { background: #EFEAF8; border-radius: 10px; padding: .35rem .7rem; color: var(--sg-ink); }
.ex-arrow { color: var(--sg-violet-dk); font-weight: 800; }
.ex-time { border-left: 3px solid #E0D8F0; margin-left: .5rem; padding-left: 1.2rem; }
.ex-time .ex-card { position: relative; }
.ex-time .ex-card::before { content: ''; position: absolute; left: -1.62rem; top: 1.25rem;
  width: 13px; height: 13px; border-radius: 50%; background: var(--sg-violet-dk);
  box-shadow: 0 0 0 4px #F6F4FB; }
.ex-time .ex-card.old::before { background: #A39BBC; }
.ex-badge { display: inline-block; font-size: .72rem; font-weight: 700; padding: .15rem .55rem;
  border-radius: 999px; margin-left: .4rem; vertical-align: 2px; }
@media (max-width: 760px) { .ex-vs { grid-template-columns: 1fr; }
  .ex-bar { grid-template-columns: 110px 1fr 52px; } .ex-dots { grid-template-columns: repeat(16, 1fr); } }
</style>
"""


# ---------- small drawing helpers (plain HTML, no extra libraries) ----------

def _pct(x, digits=0):
    return f"{x * 100:.{digits}f}%"


def _md(html):
    st.markdown(html, unsafe_allow_html=True)


def question(number, title, answer):
    _md(f'<div class="ex-q"><div class="q">EXPERIMENT {number}</div><h3>{title}</h3>'
        f'<p>{answer}</p></div>')


def heading(title, sub=""):
    _md(f'<div class="ex-h">{title}</div>' + (f'<div class="ex-sub">{sub}</div>' if sub else ""))


def tiles(items):
    """items: (value, label, description, colour)"""
    _md('<div class="ex-tiles">' + "".join(
        f'<div class="ex-tile"><div class="v" style="color:{c}">{v}</div>'
        f'<div class="l">{l}</div><div class="d">{d}</div></div>' for v, l, d, c in items)
        + '</div>')


def bars(groups, note=""):
    """groups: [(group title, [(label, value 0-1, colour), ...]), ...]"""
    out = ""
    for title, rows in groups:
        out += f'<div class="ex-group"><div class="ex-group-t">{title}</div>'
        for label, value, colour in rows:
            out += (f'<div class="ex-bar"><span>{label}</span><div class="ex-track">'
                    f'<div class="ex-fill" style="width:{value * 100:.1f}%;background:{colour}">'
                    f'</div></div><span class="ex-val">{_pct(value)}</span></div>')
        out += '</div>'
    _md(f'<div class="ex-card">{out}'
        + (f'<div class="ex-sub" style="margin:0">{note}</div>' if note else "") + '</div>')


def dots(caught, missed, caught_label, missed_label):
    """One dot per scam message: filled = caught, grey = missed."""
    cells = ('<div class="ex-dot" style="background:#7C3AED"></div>' * caught
             + '<div class="ex-dot" style="background:#E2DCEE"></div>' * missed)
    _md(f'<div class="ex-card"><div class="ex-dots">{cells}</div><div class="ex-legend">'
        f'<span><i style="background:#7C3AED"></i>{caught_label}</span>'
        f'<span><i style="background:#E2DCEE"></i>{missed_label}</span></div></div>')


def meaning(text):
    _md(f'<div class="ex-mean"><b>What this means:</b> {text}</div>')


def scores_table(s16, conditions):
    rows = []
    for cond in conditions:
        for test in TESTS:
            m = s16["results"][cond]["tests"][test]
            (tn, fp), (fn, tp) = m["confusion"]
            rows.append({"Model": COND[cond][0], "Test set": TEST_LABEL[test], "Messages": m["n"],
                         "Accuracy": _pct(m["accuracy"], 1),
                         "Precision (scam)": _pct(m["spam_precision"], 1),
                         "Recall (scam)": _pct(m["spam_recall"], 1),
                         "F1-score (scam)": _pct(m["spam_f1"], 1),
                         "Scams caught (TP)": tp, "Scams missed (FN)": fn,
                         "False alarms (FP)": fp, "Normal passed (TN)": tn})
    return pd.DataFrame(rows)


def glossary():
    st.markdown(
        "- **Accuracy**: out of all messages, how many got the right answer.\n"
        "- **Recall (scam)**: out of all real scams, how many were caught.\n"
        "- **Precision (scam)**: out of all messages flagged as scams, how many really were scams "
        "(low precision = many false alarms).\n"
        "- **F1-score**: one number that balances recall and precision.\n"
        "- **TP / FN / FP / TN**: scams caught, scams missed, normal messages wrongly flagged, "
        "normal messages correctly passed.")


# ---------- the four tabs ----------

def experiment_1(s16):
    m = s16["results"]["C0_english_only"]["tests"]["English"]
    (tn, fp), (fn, tp) = m["confusion"]
    question(1, "How well does the model catch scams written in English?",
             f"<b>Very well for normal messages, fairly well for scams.</b> Trained only on "
             f"English messages, the model caught <b>{tp} of {tp + fn}</b> English scams and "
             f"never wrongly flagged a normal message. This is the starting point the other "
             f"experiments are compared with.")
    tiles([(_pct(m["spam_recall"]), "Scams caught", f"{tp} of {tp + fn} scam messages", "#7C3AED"),
           (f"{fp}", "False alarms", f"out of {tn + fp:,} normal messages", "#15803D"),
           (_pct(m["accuracy"], 1), "Correct overall", f"out of {m['n']:,} test messages", "#1E1035")])
    heading("Every scam message in the English test",
            "Each dot is one scam message the model had never seen before.")
    dots(tp, fn, f"Caught ({tp})", f"Missed ({fn})")
    meaning("Naive Bayes learns which words appear more often in scams. In English it "
            "works well, but it misses some scams that use ordinary, polite wording. "
            "Because it never raised a false alarm, people can trust a \"Likely a scam\" result.")
    with st.expander("Technical details"):
        st.dataframe(scores_table(s16, ["C0_english_only"]).query("`Test set` == 'English'"),
                     hide_index=True, width="stretch")
        st.caption("Model C0: TF-IDF + Multinomial Naive Bayes, trained on 4,550 English messages "
                   "(Mendeley SMS Phishing dataset + SMS Spam Collection). Test set: 1,135 English "
                   "messages kept apart by template group.")
        glossary()


def experiment_2(s16):
    r = s16["results"]
    c0, c1, c2 = (r[k]["tests"] for k in COND)
    question(2, "Does teaching the model Malay help it catch local scams?",
             f"<b>Yes, by a lot.</b> The English-only model caught just "
             f"<b>{_pct(c0['Malay']['spam_recall'])}</b> of Malay scams. After adding 4,550 Malay "
             f"messages to the training data, it caught <b>{_pct(c1['Malay']['spam_recall'])}</b>, "
             f"with no extra false alarms.")
    tiles([(f"{_pct(c0['Malay']['spam_recall'])} → {_pct(c1['Malay']['spam_recall'])}",
            "Malay scams caught", "English-only → English + Malay", "#7C3AED"),
           (f"{_pct(c0['Mixed']['spam_recall'])} → {_pct(c1['Mixed']['spam_recall'])}",
            "Mixed-language scams caught", "Malay and English in one message", "#7C3AED"),
           (f"{_pct(c0['English']['spam_recall'])} → {_pct(c1['English']['spam_recall'])}",
            "English scams caught", "English did not get worse", "#1E1035")])
    heading("Scams caught, by language",
            "Longer bars are better. Grey: trained on English only. Purple: trained on English and Malay.")
    bars([(TEST_LABEL[t], [(COND["C0_english_only"][0], c0[t]["spam_recall"], COND["C0_english_only"][1]),
                           (COND["C1_bilingual_no_smote"][0], c1[t]["spam_recall"],
                            COND["C1_bilingual_no_smote"][1])]) for t in ("Malay", "Mixed", "English")])
    meaning("A model only recognises words it has seen. Malay scam words such as "
            "<i>disekat</i>, <i>sahkan</i> or <i>tahniah</i> never appeared in English training "
            "data, so the English-only model let most Malay scams through. Adding Malay "
            "messages taught it these words.")

    heading("Extra test: does balancing the data with SMOTE help?",
            "Only about 1 in 11 training messages is a scam. SMOTE creates extra artificial "
            "scam examples so both groups are the same size.")
    cv = s16["cv"]
    cards = ""
    for key, pick in (("C1_bilingual_no_smote", True), ("C2_bilingual_smote", False)):
        t = r[key]["tests"]["English"]
        (tn, fp), (fn, tp) = t["confusion"]
        cards += (f'<div class="ex-card{" ex-pick" if pick else ""}">'
                  f'<div class="ex-group-t">{COND[key][0]}</div>'
                  f'<div class="ex-mini"><span>English scams caught</span><b>{tp} of {tp + fn}</b>'
                  f'<span>False alarms on normal messages</span><b>{fp}</b>'
                  f'<span>Overall score in training checks (F1)</span><b>{cv[key]["mean_spam_f1"]:.3f}</b>'
                  f'</div></div>')
    _md(f'<div class="ex-vs">{cards}</div>')
    meaning("SMOTE caught more English scams, but it also raised false alarms on "
            f"{r['C2_bilingual_smote']['tests']['English']['confusion'][0][1]} normal messages. "
            "A scam checker that keeps warning about real bank or delivery messages quickly loses "
            "people's trust, and SMOTE also scored lower overall in the five training checks "
            "(cross-validation). So the app uses <b>English + Malay without SMOTE</b>.")
    with st.expander("Technical details"):
        st.dataframe(scores_table(s16, list(COND)), hide_index=True, width="stretch")
        st.caption(f"5-fold group cross-validation, mean spam F1 on training data: "
                   f"no SMOTE {cv['C1_bilingual_no_smote']['mean_spam_f1']:.4f}, "
                   f"SMOTE {cv['C2_bilingual_smote']['mean_spam_f1']:.4f}. SMOTE creates synthetic "
                   "TF-IDF vectors, not readable messages. Malay and mixed test sets are "
                   "AI-assisted translations, so they do not prove performance on naturally "
                   "written Malay scams.")
        glossary()


def experiment_3(s17):
    a, b = s17["A_character"], s17["B_concept"]
    worst = {t: a[t]["emoji"] for t in TESTS}
    question(3, "Can scammers fool the model by hiding words with emojis?",
             "<b>A little, and Safeguard's emoji handling undoes it.</b> When words are spelt "
             "with look-alike emoji letters, the model misses more scams. Turning those letters "
             "back into normal letters brings it back to its usual level.")
    _md('<div class="ex-card"><div class="ex-group-t">What the trick looks like</div>'
        '<div class="ex-demo"><span class="ex-chip">🅰️CCOUNT 🅱️LOCKED</span>'
        '<span class="ex-arrow">→ Safeguard reads →</span><span class="ex-chip">ACCOUNT BLOCKED</span></div>'
        '<div class="ex-demo" style="margin-top:.5rem"><span class="ex-chip">Claim your 🎁</span>'
        '<span class="ex-arrow">→ Safeguard reads →</span><span class="ex-chip">Claim your gift</span></div></div>')
    heading("A. Look-alike letters: scams caught",
            "The two longest words in every test message were disguised with emoji letters "
            "(the hardest of the three disguise styles tested).")
    groups = []
    for t in TESTS:
        groups.append((TEST_LABEL[t], [
            ("Disguised, no emoji fix", worst[t]["disguised"]["spam_recall"], "#E0A0A6"),
            ("Disguised, with emoji fix", worst[t]["restored"]["spam_recall"], "#7C3AED")]))
    bars(groups)
    eng, mix = worst["English"], worst["Mixed"]
    meaning(f"Without the fix, English scam detection dropped to "
            f"{_pct(eng['disguised']['spam_recall'], 1)} and mixed-language to "
            f"{_pct(mix['disguised']['spam_recall'], 1)}. With Safeguard's letter restoration "
            f"they went back to {_pct(eng['restored']['spam_recall'], 1)} and "
            f"{_pct(mix['restored']['spam_recall'], 1)}, the same as the undisguised messages.")

    heading("B. Picture emojis: scams caught",
            "Keywords were decorated with an emoji (\"parcel 📦\") or replaced by one (\"📦\").")
    groups = []
    for t in TESTS:
        d = b[t]["substitution"]
        groups.append((f"{TEST_LABEL[t]} (word replaced by emoji)", [
            ("Emoji ignored", d["raw"]["spam_recall"], "#E0A0A6"),
            ("Emoji turned into a word", d["mapped"]["spam_recall"], "#7C3AED")]))
    bars(groups)
    meaning("Turning picture emojis into words gave a small improvement in English and "
            "mixed-language messages and made no difference in Malay. The effect is small "
            "because most scam messages still contain enough normal words to be caught.")
    with st.expander("Technical details"):
        rows = []
        for t in TESTS:
            for style in ("circled", "fullwidth", "emoji"):
                d = a[t][style]
                rows.append({"Test set": TEST_LABEL[t], "Disguise style": style,
                             "Original accuracy": _pct(a[t]["original"]["accuracy"], 1),
                             "Disguised accuracy": _pct(d["disguised"]["accuracy"], 1),
                             "Restored accuracy": _pct(d["restored"]["accuracy"], 1),
                             "Disguised recall": _pct(d["disguised"]["spam_recall"], 1),
                             "Restored recall": _pct(d["restored"]["spam_recall"], 1)})
        st.markdown("**A. Look-alike letters (circled ⓢ, fullwidth ｓ, emoji 🅰️)**")
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        rows = []
        for t in TESTS:
            for kind in ("decorative", "substitution"):
                d = b[t][kind]
                rows.append({"Test set": TEST_LABEL[t], "Type": kind, "Messages": b[t]["original"]["n"],
                             "Original recall": _pct(b[t]["original"]["spam_recall"], 1),
                             "Emoji ignored recall": _pct(d["raw"]["spam_recall"], 1),
                             "Emoji→word recall": _pct(d["mapped"]["spam_recall"], 1),
                             "Emoji ignored accuracy": _pct(d["raw"]["accuracy"], 1),
                             "Emoji→word accuracy": _pct(d["mapped"]["accuracy"], 1)})
        st.markdown("**B. Concept emojis**")
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        st.caption("Disguised versions were built from the held-out test sets only; nothing here "
                   "was used for training. Part B uses only messages containing a mappable keyword.")


def archived():
    _md('<div class="ex-q"><div class="q">BEFORE THE FINAL MODEL</div>'
        '<h3>Why the earlier models were set aside</h3>'
        '<p>Models A to E were trained on an earlier 6,000-message dataset whose original source '
        'could not be verified. They scored <b>100%</b> on their own test set, which looked '
        'perfect, but on real-world financial scams they scored only <b>about 66–70%</b>. A test '
        'that is too easy hides problems, so the project restarted with verified public '
        'datasets. These results are kept for transparency and are <b>not used by the app</b>.</p></div>')
    data = {"Model A": [1.0, .933, .952, .656], "Model B": [1.0, .833, .962, .699],
            "Model C (early)": [1.0, .85, .962, .699]}
    evals = [("Own synthetic test (1,200)", "Too easy: every model scored 100%"),
             ("60-message challenge set", "Hand-picked tricky messages"),
             ("Public English test (1,034)", "SMS Spam Collection"),
             ("Real financial scams (419)", "The weakest point")]
    colours = ["#C9C2DA", "#A39BBC", "#7E7599"]
    groups = [(f'{name} <span class="ex-badge" style="background:#F1EDF8;color:#6B6383">{hint}</span>',
               [(m, v[i], c) for (m, v), c in zip(data.items(), colours)])
              for i, (name, hint) in enumerate(evals)]
    heading("Accuracy of the earlier models")
    bars(groups)
    heading("How the project got to the final model")
    _md('<div class="ex-time">'
        '<div class="ex-card old"><b>Earlier models A–E</b><div class="ex-sub" style="margin:.2rem 0 0">'
        'Unverified 6,000-message dataset · perfect on its own test, weak on real financial scams.</div></div>'
        '<div class="ex-card old"><b>Restart with verified data</b><div class="ex-sub" style="margin:.2rem 0 0">'
        'Public English datasets (Mendeley, SMS Spam Collection) plus Malay translated from '
        'independent sources (IMC 2025 reports, NUS corpus); tests separated by template group.</div></div>'
        '<div class="ex-card"><b>Final model: English + Malay, no SMOTE</b>'
        '<span class="ex-badge" style="background:#F1EAFE;color:#7C3AED">Used in the app</span>'
        '<div class="ex-sub" style="margin:.2rem 0 0">Chosen in Experiment 2.</div></div></div>')


def show_admin_experiments():
    require_admin()
    admin_header("Experiments", "What the tests show about how well Safeguard detects scams")
    st.markdown(CSS, unsafe_allow_html=True)
    metrics = load_metrics()
    s16, s17 = metrics.get("step16", {}), metrics.get("step17", {})
    if not s16 or not s17:
        st.error("The experiment results file (model_metrics.json) is missing.")
        return

    c1 = s16["results"]["C1_bilingual_no_smote"]
    n_test = sum(c1["tests"][t]["n"] for t in TESTS)
    tiles([(f"{c1['train_rows']:,}", "Training messages", "4,550 English + 4,550 Malay", "#1E1035"),
           (f"{n_test:,}", "Test messages", "Never seen during training", "#1E1035"),
           ("3", "Test languages", "English, Malay and mixed", "#1E1035")])
    st.write("")
    t1, t2, t3, t4 = st.tabs(["1 · English baseline", "2 · Adding Malay", "3 · Emoji tricks",
                              "Earlier models (archived)"])
    with t1:
        experiment_1(s16)
    with t2:
        experiment_2(s16)
    with t3:
        experiment_3(s17)
    with t4:
        archived()
