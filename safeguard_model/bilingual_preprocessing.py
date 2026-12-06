"""Reusable Malay-English SMS preprocessing for Dataset 2 experiments.

Keep the original naive_bayes_dataset2_preprocess.py unchanged for diagnostic tests.
Set use_validated=False to use the original Malay stemmer, or True for the
lexicon-validated stemmer. English stemming and all other steps are identical.

Requires the original malay-words-v2.json in the same folder, and the
NLTK corpora stopwords, words, wordnet already installed on your machine.
"""

import re
import json
from pathlib import Path
from nltk.corpus import stopwords, words, wordnet
from nltk.stem import PorterStemmer, WordNetLemmatizer
from emoji_character_normalization import normalize_emoji_characters

# =========================
# DOWNLOAD NLTK STOPWORDS AND WORDS 
# =========================


# =========================
# STOP-WORD SETS 
# =========================

# English stop words
english_stopwords = set(stopwords.words("english"))

# Keep important negation words
important_words = {
    "no",
    "not",
    "nor"
}

english_stopwords = english_stopwords - important_words

# Malay stop words
malay_stopwords = {
    "yang",
    "dan",
    "di",
    "ke",
    "dari",
    "daripada",
    "untuk",
    "utk",
    "dengan",
    "pada",
    "dalam",
    "ini",
    "itu",
    "adalah",
    "sebagai",
    "oleh",
    "satu",
    "sebuah"
}


# Combine English + Malay stop words
all_stopwords = english_stopwords.union(malay_stopwords)

# =========================
# STEMMERS
# =========================

porter_stemmer = PorterStemmer()
wordnet_lemmatizer = WordNetLemmatizer()

# =========================
# MALAY ROOT MAPPING
# Domain-relevant exceptions / validated forms
# =========================

malay_root_map = {
    "perbankan": "bank",
    "penipuan": "tipu",
    "pelaburan": "labur",
    "memerlukan": "perlu",
    "menerima": "terima",
    "menawarkan": "tawar",
    "membayar": "bayar"
}

# =========================
# SIMPLIFIED MALAY STEMMER 
# Adapted from Lee, Othman & Mohamad (2013)
# =========================

def stem_malay(word):

    # -------------------------
    # 0. Check known root mapping
    # -------------------------

    if word in malay_root_map:
        return malay_root_map[word]

    # -------------------------
    # 1. Remove suffix
    # -------------------------

    suffixes = ["kan", "an", "i"]

    for suffix in suffixes:
        if word.endswith(suffix):
            stem = word[:-len(suffix)]

            if len(stem) >= 3:
                word = stem
                break

    # -------------------------
    # 2. Remove simple prefixes
    # -------------------------

    prefixes = [
        "memper",
        "peng",
        "pen",
        "pem",
        "per",
        "ber",
        "ter",
        "di",
        "ke",
        "se"
    ]

    for prefix in prefixes:
        if word.startswith(prefix):
            stem = word[len(prefix):]

            if len(stem) >= 3:
                word = stem
                break

    # -------------------------
    # 3. Selected morphographemic rules
    # -------------------------

    # meny- → s-
    # Example: menyedia → sedia
    if word.startswith("meny") and len(word) > 4:
        word = "s" + word[4:]

    return word

# =========================
# MALAY LEXICON
# =========================

with open(Path(__file__).with_name("malay-words-v2.json"), "r", encoding="utf-8") as file:
    malay_data = json.load(file)

# Convert Malay word list to a set for faster lookup
malay_lexicon = set(
    word.lower()
    for word in malay_data
    if isinstance(word, str)
)

# =========================
# MALAY SMS / SLANG EXTENSION //
# =========================

malay_slang = {
    "dah",
    "nak",
    "tak",
    "jap",
    "je",
    "la",
    "lah",
    "ni",
    "tu",
    "apa2"
}

# Add informal Malay words to the main Malay lexicon
malay_lexicon.update(malay_slang)

# =========================
# ENGLISH LEXICON //
# =========================

english_lexicon = set(
    word.lower()
    for word in words.words()
)



# =========================
# ENGLISH WORD CHECKER //
# =========================

def is_english_word(word):

    # Exact dictionary match
    if word in english_lexicon:
        return True

    # Try noun base form
    noun_form = wordnet_lemmatizer.lemmatize(word, pos="n")

    if noun_form in english_lexicon:
        return True

    # Try verb base form
    verb_form = wordnet_lemmatizer.lemmatize(word, pos="v")

    if verb_form in english_lexicon:
        return True

    return False

# =========================
# LEXICON-VALIDATED MALAY STEMMER
# Experimental version
# =========================

# Additional verified Malay root words
supplemental_malay_roots = {
    "lulus",
    "sah"
}

# Lexicon used specifically for root validation
malay_root_lexicon = malay_lexicon | supplemental_malay_roots

def stem_malay_validated(word):

    original_word = word

    # Verified ambiguous morphological cases
    validated_root_overrides = {
        "mengemas": "kemas",
        "mengekalkan": "kekal"
    }

    if word in validated_root_overrides:
        return validated_root_overrides[word]

    # 1. Check known root mappings first
    if word in malay_root_map:
        return malay_root_map[word]

    # 2. Generate candidate roots
    candidates = []

    suffixes = ["kan", "an", "i"]

    prefixes = [
    "memper", "menge", "meng", "men",
    "peng", "pen", "pem", "per",
    "ber", "ter", "di", "ke", "se"
    ]

    # Suffix removal candidates
    for suffix in suffixes:
        if word.endswith(suffix):
            candidate = word[:-len(suffix)]

            if len(candidate) >= 3:
                candidates.append(candidate)

    # Prefix removal candidates
    for prefix in prefixes:
        if word.startswith(prefix):
            candidate = word[len(prefix):]

            if len(candidate) >= 3:
                candidates.append(candidate)

    # Combined suffix + prefix removal
    for suffix in suffixes:
        if word.endswith(suffix):

            without_suffix = word[:-len(suffix)]

            for prefix in prefixes:
                if without_suffix.startswith(prefix):

                    candidate = without_suffix[len(prefix):]

                    if len(candidate) >= 3:
                        candidates.append(candidate)

    # Selected morphographemic rule:
    # meny- -> s-
    if word.startswith("meny") and len(word) > 4:

        restored_word = "s" + word[4:]

        # Candidate after prefix transformation
        candidates.append(restored_word)

        # Candidate after prefix transformation
        # and suffix removal
        for suffix in suffixes:

            if restored_word.endswith(suffix):

                candidate = restored_word[:-len(suffix)]

                if len(candidate) >= 3:
                   candidates.append(candidate)

    # Selected morphographemic rule:
    # pen- -> t-
    if word.startswith("pen") and len(word) > 3:

        restored_word = "t" + word[3:]

        # Candidate after prefix transformation
        candidates.append(restored_word)

        # Candidate after prefix transformation
        # and suffix removal
        for suffix in suffixes:

            if restored_word.endswith(suffix):

                candidate = restored_word[:-len(suffix)]

                if len(candidate) >= 3:
                    candidates.append(candidate)

    # Selected morphographemic rule:
    # peny- -> s-
    if word.startswith("peny") and len(word) > 4:

        restored_word = "s" + word[4:]

        # Candidate after prefix transformation
        candidates.append(restored_word)

        # Candidate after prefix transformation
        # and suffix removal
        for suffix in suffixes:

            if restored_word.endswith(suffix):

                candidate = restored_word[:-len(suffix)]

                if len(candidate) >= 3:
                    candidates.append(candidate)

    # 3. Validate candidates against Malay lexicon
    # Prioritize candidates with more affixes removed

    valid_candidates = [
    candidate
    for candidate in candidates
    if candidate in malay_root_lexicon
    ]

    if valid_candidates:
       return min(valid_candidates, key=len)   

    # 4. No valid candidate found
    return original_word

# =========================
# MALAY STEMMER SELECTION
# =========================


def apply_malay_stemming(word, use_validated=True):

    if use_validated:
        return stem_malay_validated(word)

    return stem_malay(word)

# =========================
# TOKEN LANGUAGE ROUTING //
# =========================

def stem_token(word, use_validated=True):

    # 1. Keep tokens containing numbers unchanged
    # Examples: rm100, rm8, apa2
    if any(char.isdigit() for char in word):
        return word

    # 2. Known Malaysian SMS/slang words
    # Give these Malay priority even if another
    # lexicon happens to contain the same string
    if word in malay_slang:
        return apply_malay_stemming(word, use_validated)

    # 3. Check language lexicons
    in_malay = word in malay_lexicon
    in_english = is_english_word(word)

    # 4. Malay only → Malay stemmer
    if in_malay and not in_english:
        return apply_malay_stemming(word, use_validated)

    # 5. English only → Porter Stemmer
    if in_english and not in_malay:
        return porter_stemmer.stem(word)

    # 6. Both or unknown → preserve unchanged
    return word

def preprocess_text(message, use_validated=True, normalize_characters=False):

    # Optional emoji/Unicode character normalization
    if normalize_characters:
        message = normalize_emoji_characters(message)

    # 1. Case folding
    message = message.lower()

    # Keep numbers such as RM1,000 together as RM1000
    message = re.sub(r'(?<=\d),(?=\d)', '', message)

    # 2. Tokenization
    tokens = re.findall(r"\b\w+\b", message)

    # 3. Stop-word filtering
    filtered_tokens = [
        word for word in tokens
        if word not in all_stopwords
    ]

    # 4. Bilingual stemming
    stemmed_tokens = [
        stem_token(word, use_validated)
        for word in filtered_tokens
    ]

    return stemmed_tokens

