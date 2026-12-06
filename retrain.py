"""Step 21: retraining logic (no Streamlit code here, so it can be tested alone).

Training data for a new model = the original Model C training set
(safeguard_model/training/base_train.csv, 9,100 messages, already preprocessed)
+ every row the administrators added to the training_data table.

The original held-out test sets (English 1,135, Malay 600, mixed 126) are never
used for training. Each new model is compared with the model in use on those
test sets and on a 20% hold-out of the new data, before an administrator
decides whether to deploy it.
"""

import csv
import random
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from safeguard_training import evaluate, predict_processed, train_model

TRAINING_DIR = Path(__file__).resolve().parent / "safeguard_model" / "training"
TEST_SETS = ("English", "Malay", "Mixed")
SEED = 42
HOLDOUT = 0.2
MAX_UPLOAD_ROWS = 20000
MAX_MESSAGE_CHARS = 2000

SPAM_WORDS = {"spam", "scam", "1", "true", "yes", "fraud", "smishing", "phishing", "penipuan"}
HAM_WORDS = {"ham", "legit", "legitimate", "0", "false", "no", "normal", "not spam", "safe",
             "bukan penipuan"}
MESSAGE_COLUMNS = ("message", "text", "sms", "content", "mesej", "body")
LABEL_COLUMNS = ("label", "class", "category", "type", "is_spam", "spam")


def _key(text):
    return re.sub(r"\s+", " ", str(text)).strip().lower()


def _read_csv(name):
    with open(TRAINING_DIR / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def load_base():
    return _read_csv("base_train.csv"), _read_csv("base_test.csv")


def normalise_label(value):
    v = str(value).strip().lower()
    if v in SPAM_WORDS:
        return "spam"
    if v in HAM_WORDS:
        return "ham"
    return None


def parse_upload(frame):
    """pandas DataFrame from an uploaded CSV -> (rows, problems)."""
    cols = {c.strip().lower(): c for c in frame.columns}
    msg_col = next((cols[c] for c in MESSAGE_COLUMNS if c in cols), None)
    lab_col = next((cols[c] for c in LABEL_COLUMNS if c in cols), None)
    lang_col = cols.get("language")
    if msg_col is None or lab_col is None:
        return [], [f"The file needs a message column ({', '.join(MESSAGE_COLUMNS)}) and a "
                    f"label column ({', '.join(LABEL_COLUMNS)}). Found: {', '.join(frame.columns)}"]
    if len(frame) > MAX_UPLOAD_ROWS:
        return [], [f"The file has {len(frame):,} rows; the limit is {MAX_UPLOAD_ROWS:,}."]
    rows, problems, seen = [], [], set()
    for i, r in frame.iterrows():
        message = str(r[msg_col]).strip() if r[msg_col] is not None else ""
        label = normalise_label(r[lab_col])
        line = i + 2
        if not message or message.lower() == "nan":
            problems.append(f"Row {line}: empty message (skipped)")
        elif label is None:
            problems.append(f"Row {line}: unknown label '{r[lab_col]}' (use spam or ham)")
        elif len(message) > MAX_MESSAGE_CHARS:
            problems.append(f"Row {line}: longer than {MAX_MESSAGE_CHARS} characters (skipped)")
        elif _key(message) in seen:
            problems.append(f"Row {line}: duplicate of an earlier row (skipped)")
        else:
            seen.add(_key(message))
            lang = str(r[lang_col]).strip().lower() if lang_col and str(r[lang_col]) != "nan" else ""
            rows.append({"message": message, "label": label, "language": lang or None})
    return rows, problems


def _split(rows):
    """Stratified 80/20 split of the new rows (seed 42). Too few rows -> no hold-out."""
    rng = random.Random(SEED)
    train, hold = [], []
    for label in ("spam", "ham"):
        part = [r for r in rows if r["label"] == label]
        rng.shuffle(part)
        k = int(round(len(part) * HOLDOUT)) if len(part) >= 5 else 0
        hold += part[:k]
        train += part[k:]
    return train, hold


def model_as_dict(model):
    """SafeguardModel instance -> the dict format used by safeguard_training."""
    return {"vocabulary": model.vocab, "idf": model.idf, "feature_log_prob": model.flp,
            "class_log_prior": model.prior, "classes": model.classes}


def run_retraining(new_rows, preprocess, current_model, progress=None):
    """new_rows: training_data rows (message, label).
    preprocess: function(message) -> processed text (the app's full pipeline).
    current_model: dict of the model now in use (for comparison).
    Returns a dict with metrics, warnings and the final model to deploy."""
    say = progress or (lambda *_: None)
    base_train, base_test = load_base()
    base_keys = {_key(r["message"]): r["label"] for r in base_train}
    test_keys = {_key(r["message"]) for r in base_test}

    warnings, clean, seen = [], [], set()
    dup_base = dup_test = conflict = dup_new = 0
    for r in new_rows:
        k = _key(r["message"])
        if k in test_keys:
            dup_test += 1                          # never let test messages into training
        elif k in base_keys:
            if base_keys[k] != r["label"]:
                conflict += 1
            dup_base += 1
        elif k in seen:
            dup_new += 1
        else:
            seen.add(k)
            clean.append(r)
    if dup_test:
        warnings.append(f"{dup_test} new message(s) are identical to test-set messages and "
                        "were left out so the evaluation stays fair.")
    if dup_base:
        warnings.append(f"{dup_base} new message(s) were already in the original training set "
                        f"and were skipped ({conflict} of them had the opposite label).")
    if dup_new:
        warnings.append(f"{dup_new} duplicate new message(s) were skipped.")
    if not clean:
        raise ValueError("There are no new, unique training messages to learn from yet.")

    say("Preprocessing the new messages…")
    for r in clean:
        r["proc"] = preprocess(r["message"])
    new_train, holdout = _split(clean)
    if not holdout:
        warnings.append("Fewer than 5 messages of a label, so no hold-out check of the new "
                        "data was possible. Add more examples for a fair test.")

    say("Training the candidate model…")
    texts = [r["proc"] for r in base_train] + [r["proc"] for r in new_train]
    labels = [r["label"] for r in base_train] + [r["label"] for r in new_train]
    candidate = train_model(texts, labels)

    say("Comparing with the model in use…")
    results = {}
    for name in TEST_SETS:
        rows = [r for r in base_test if r["test_set"] == name]
        x, y = [r["proc"] for r in rows], [r["label"] for r in rows]
        results[name] = {"current": evaluate(current_model, x, y),
                         "candidate": evaluate(candidate, x, y)}
    if holdout:
        x, y = [r["proc"] for r in holdout], [r["label"] for r in holdout]
        results["New data (20% hold-out)"] = {"current": evaluate(current_model, x, y),
                                              "candidate": evaluate(candidate, x, y)}
        cur_p = predict_processed(current_model, x)
        new_p = predict_processed(candidate, x)
        examples = [{"message": r["message"], "label": r["label"],
                     "current_spam_p": round(a, 3), "new_spam_p": round(b, 3)}
                    for r, a, b in zip(holdout, cur_p, new_p)]
    else:
        examples = []

    for name in TEST_SETS:
        c, n = results[name]["current"], results[name]["candidate"]
        if n["spam_recall"] < c["spam_recall"] - 0.02 or n["accuracy"] < c["accuracy"] - 0.02:
            warnings.append(f"On the {name} test set the new model is more than 2 points worse "
                            "than the current one. Check the new data before deploying.")

    say("Training the final model on all new data…")
    final_texts = [r["proc"] for r in base_train] + [r["proc"] for r in clean]
    final_labels = [r["label"] for r in base_train] + [r["label"] for r in clean]
    now = datetime.now(timezone(timedelta(hours=8)))
    version = f"ModelC-retrained-{now:%Y%m%d-%H%M}"
    final = train_model(final_texts, final_labels,
                        meta={"version": version, "condition": "C1_bilingual_no_smote+admin_data"})
    return {"version": version, "base_rows": len(base_train), "new_rows": len(clean),
            "new_train_rows": len(new_train), "holdout_rows": len(holdout),
            "new_spam": sum(r["label"] == "spam" for r in clean),
            "new_ham": sum(r["label"] == "ham" for r in clean),
            "results": results, "warnings": warnings, "examples": examples, "model": final}
