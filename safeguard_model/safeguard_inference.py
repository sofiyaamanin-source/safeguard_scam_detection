"""Safeguard - Model C inference (used by Step 17 and by the Streamlit app).

Loads the exported model file safeguard_model_c.json (TF-IDF vocabulary,
IDF weights and Multinomial Naive Bayes log-probabilities) and reproduces
scikit-learn's prediction with plain Python, so the app does not depend on
a particular scikit-learn version or on pickle files.

Pipeline for one message (same order as training, plus optional emoji steps):
  1. emoji/Unicode character restoration  (🅱️UY N🅾️W -> BUY NOW)   [optional]
  2. concept emoji mapping               (📦 -> parcel)            [optional]
  3. contact normalisation (URL/e-mail/phone -> placeholders)
  4. Model C bilingual preprocessing (validated Malay stemmer, Porter,
     stop-words)
  5. TF-IDF (l2) -> Multinomial Naive Bayes
"""

import json
import math
import re
from collections import Counter
from pathlib import Path

from bilingual_preprocessing import preprocess_text
from emoji_character_normalization import normalize_emoji_characters
from emoji_concept_preprocessing import map_emojis_to_text

HERE = Path(__file__).resolve().parent

URL_RE = re.compile(r"(https?://\S+|www\.\S+|\b[a-z0-9-]+\.(?:com|net|org|info|ly|co|me|io|xyz|top|us|uk|my)(?:/\S*)?)", re.I)
EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
PHONE_RE = re.compile(r"(?<!\w)\+?\d[\d\s().-]{6,}\d(?!\w)")


def normalize_contacts(text):
    text = EMAIL_RE.sub("<EMAIL>", str(text))
    text = URL_RE.sub("<URL>", text)
    return PHONE_RE.sub("<PHONE>", text)


class SafeguardModel:
    def __init__(self, path=None, data=None):
        if data is None:  # Step 21: a retrained model can be passed as a dict
            path = Path(path) if path else HERE / "safeguard_model_c.json"
            data = json.loads(path.read_text(encoding="utf-8"))
        self.meta = {k: data[k] for k in ("format", "condition", "train_rows", "preprocessing",
                                          "version") if k in data}
        self.classes = data["classes"]
        self.prior = data["class_log_prior"]
        self.flp = data["feature_log_prob"]
        self.idf = data["idf"]
        self.vocab = data["vocabulary"]
        self.token_re = re.compile(data["token_pattern"])

    def preprocess(self, message, restore_characters=True, map_emojis=True):
        steps = [("Original", message)]
        text = message
        if restore_characters:
            text = normalize_emoji_characters(text)
            steps.append(("Emoji/Unicode letters restored", text))
        if map_emojis:
            text = map_emojis_to_text(text)
            steps.append(("Concept emojis mapped", text))
        text = normalize_contacts(text)
        steps.append(("Links/e-mails/phones masked", text))
        tokens = preprocess_text(text, use_validated=True)
        steps.append(("Model C tokens (stop-words removed, stemmed)", " ".join(tokens)))
        return " ".join(tokens), steps

    def _vector(self, processed):
        counts = Counter(t for t in self.token_re.findall(processed.lower()) if t in self.vocab)
        vec = {self.vocab[t]: c * self.idf[self.vocab[t]] for t, c in counts.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {i: v / norm for i, v in vec.items()}, counts

    def predict(self, message, restore_characters=True, map_emojis=True):
        processed, steps = self.preprocess(message, restore_characters, map_emojis)
        vec, counts = self._vector(processed)
        scores = [self.prior[c] + sum(v * self.flp[c][i] for i, v in vec.items())
                  for c in range(len(self.classes))]
        m = max(scores)
        exps = [math.exp(s - m) for s in scores]
        probs = {self.classes[c]: exps[c] / sum(exps) for c in range(len(self.classes))}
        label = self.classes[scores.index(m)]
        spam_i = self.classes.index("spam")
        contrib = sorted(((t, v * (self.flp[spam_i][i] - self.flp[1 - spam_i][i]))
                          for t, i in ((t, self.vocab[t]) for t in counts) for v in [vec[i]]),
                         key=lambda x: -abs(x[1]))
        return {"label": label, "spam_probability": probs["spam"], "processed": processed,
                "steps": steps, "known_tokens": len(counts), "top_terms": contrib[:8]}
