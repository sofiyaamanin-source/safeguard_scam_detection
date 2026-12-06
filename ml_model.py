"""Loads the Safeguard Model C classifier for the Streamlit app.

The original model lives in safeguard_model/safeguard_model_c.json (Step 16).
Step 21: if an administrator has deployed a retrained model, that version is
loaded from the database instead, and the admin's extra emoji rules are added
to the built-in ones. The classifier is TF-IDF + Multinomial Naive Bayes stored
as plain JSON, so no pickle/joblib file or scikit-learn is needed.
"""

import json
import sys
from pathlib import Path

import streamlit as st

MODEL_DIR = Path(__file__).resolve().parent / "safeguard_model"
ORIGINAL_VERSION = "ModelC-bilingual-v1-2026-11-24"
MODEL_VERSION = ORIGINAL_VERSION        # kept for older imports; use current_model_version()

if str(MODEL_DIR) not in sys.path:
    sys.path.insert(0, str(MODEL_DIR))


def _ensure_nltk():
    import nltk
    for resource, name in (("corpora/stopwords", "stopwords"), ("corpora/words", "words"),
                           ("corpora/wordnet", "wordnet"), ("corpora/omw-1.4", "omw-1.4")):
        try:
            nltk.data.find(resource)
        except LookupError:
            nltk.download(name, quiet=True)


def apply_emoji_rules(rules):
    """Built-in emoji rules + the administrator's rules from the database."""
    import emoji_character_normalization as letters
    import emoji_concept_preprocessing as concepts
    concepts.EMOJI_TO_WORD.clear()
    concepts.EMOJI_TO_WORD.update(concepts.BUILT_IN_EMOJI_TO_WORD)
    letters.EMOJI_LETTERS.clear()
    letters.EMOJI_LETTERS.update(letters.BUILT_IN_EMOJI_LETTERS)
    for r in rules or []:
        if r["kind"] == "letter":
            letters.EMOJI_LETTERS[r["emoji"]] = r["replacement"]
        else:
            concepts.EMOJI_TO_WORD[r["emoji"]] = r["replacement"]


@st.cache_resource(show_spinner="Loading Safeguard model...")
def load_model():
    _ensure_nltk()
    from safeguard_inference import SafeguardModel
    from database_ml import get_active_model, list_emoji_mappings
    try:
        apply_emoji_rules(list_emoji_mappings())
    except Exception:          # tables not created yet -> built-in rules only
        apply_emoji_rules([])
    try:
        active = get_active_model()
    except Exception:
        active = None
    if active:
        version, data = active
        model = SafeguardModel(data=data)
    else:
        version = ORIGINAL_VERSION
        model = SafeguardModel(MODEL_DIR / "safeguard_model_c.json")
    model.version = version
    return model


def current_model_version():
    return getattr(load_model(), "version", ORIGINAL_VERSION)


def reload_model():
    """Call after deploying a model or changing emoji rules."""
    load_model.clear()


@st.cache_data
def load_metrics():
    path = MODEL_DIR / "model_metrics.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
