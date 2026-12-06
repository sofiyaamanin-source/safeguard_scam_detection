"""Safeguard - retraining Model C inside the app (Step 21).

Re-implements exactly what Step 16 did with scikit-learn, in plain Python, so
the admin can retrain without installing scikit-learn:

  TfidfVectorizer(lowercase=True)   token pattern (?u)\\b\\w\\w+\\b, raw counts,
                                    smooth idf = ln((1+n)/(1+df)) + 1, l2 norm,
                                    vocabulary sorted alphabetically
  MultinomialNB(alpha=1.0)          feature_log_prob = log((Nc,i + 1)/(Nc + V)),
                                    class_log_prior = log(class count / n)

The result is the same JSON format as safeguard_model_c.json
("safeguard-model-c-json-v1"), so SafeguardModel can load it directly.
Verified against the Step 16 export (see Step 21 log).
"""

import math
import re
from collections import Counter

TOKEN_PATTERN = r"(?u)\b\w\w+\b"
_TOKEN_RE = re.compile(TOKEN_PATTERN)
LABELS = ("ham", "spam")


def _tokens(text):
    return _TOKEN_RE.findall(str(text).lower())


def train_model(processed_texts, labels, meta=None, alpha=1.0):
    """processed_texts: already preprocessed strings; labels: 'ham'/'spam'."""
    docs = [Counter(_tokens(t)) for t in processed_texts]
    labels = [str(l) for l in labels]
    n = len(docs)
    df = Counter()
    for d in docs:
        df.update(d.keys())
    terms = sorted(df)
    vocab = {t: i for i, t in enumerate(terms)}
    idf = [math.log((1 + n) / (1 + df[t])) + 1.0 for t in terms]

    classes = sorted(set(labels))
    if classes != list(LABELS):
        raise ValueError("Training data must contain both 'ham' and 'spam' messages.")
    feature_count = {c: [0.0] * len(terms) for c in classes}
    for d, y in zip(docs, labels):
        vec = {vocab[t]: c * idf[vocab[t]] for t, c in d.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        row = feature_count[y]
        for i, v in vec.items():
            row[i] += v / norm
    counts = Counter(labels)
    flp, prior = [], []
    for c in classes:
        row = feature_count[c]
        total = sum(row) + alpha * len(terms)
        flp.append([math.log((v + alpha) / total) for v in row])
        prior.append(math.log(counts[c] / n))
    return {
        "format": "safeguard-model-c-json-v1", **(meta or {}),
        "train_rows": n,
        "preprocessing": "emoji restore + emoji mapping (new data only) + normalize_contacts "
                         "+ bilingual_preprocessing.preprocess_text(use_validated=True)",
        "classes": classes, "class_log_prior": prior, "feature_log_prob": flp,
        "idf": idf, "vocabulary": vocab, "token_pattern": TOKEN_PATTERN, "norm": "l2",
    }


def predict_processed(model, processed_texts):
    """Spam probabilities for already-preprocessed texts (fast, for evaluation)."""
    vocab, idf, flp, prior = (model["vocabulary"], model["idf"], model["feature_log_prob"],
                              model["class_log_prior"])
    spam = model["classes"].index("spam")
    out = []
    for text in processed_texts:
        counts = Counter(t for t in _tokens(text) if t in vocab)
        vec = {vocab[t]: c * idf[vocab[t]] for t, c in counts.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        scores = [prior[k] + sum(v / norm * flp[k][i] for i, v in vec.items())
                  for k in range(len(prior))]
        m = max(scores)
        exps = [math.exp(s - m) for s in scores]
        out.append(exps[spam] / sum(exps))
    return out


def evaluate(model, processed_texts, labels):
    probs = predict_processed(model, processed_texts)
    pred = ["spam" if p >= 0.5 else "ham" for p in probs]
    tp = sum(p == "spam" and y == "spam" for p, y in zip(pred, labels))
    fp = sum(p == "spam" and y == "ham" for p, y in zip(pred, labels))
    fn = sum(p == "ham" and y == "spam" for p, y in zip(pred, labels))
    tn = sum(p == "ham" and y == "ham" for p, y in zip(pred, labels))
    n = len(labels)
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    return {
        "n": n, "spam": tp + fn, "accuracy": round((tp + tn) / n, 4) if n else 0.0,
        "spam_precision": round(prec, 4), "spam_recall": round(rec, 4),
        "spam_f1": round(2 * prec * rec / (prec + rec), 4) if prec + rec else 0.0,
        "ham_recall": round(tn / (tn + fp), 4) if tn + fp else 0.0,
        "confusion": [[tn, fp], [fn, tp]],
    }
