"""Concept-emoji handling for the Safeguard Model C emoji experiment.

remove_emojis(text)      -> deletes pictographic emojis (Model D idea)
map_emojis_to_text(text) -> replaces selected concept emojis with a word
                            (Model E idea), e.g. 📦 -> parcel

This is DIFFERENT from emoji_character_normalization.py, which restores
letters disguised as emoji/Unicode (🅱️UY N🅾️W -> BUY NOW).
Standard library only. Written for the corrected Model C restart
(the earlier emoji_concept_preprocessing.py was not in the restart folder).
"""

import re

# Selected concept emojis common in scam / chat messages.
EMOJI_TO_WORD = {
    "📦": "parcel", "🚚": "delivery", "💰": "money", "💵": "money", "💸": "money",
    "🏦": "bank", "💳": "card", "🎁": "gift", "🏆": "prize", "🎉": "congratulations",
    "🔗": "link", "👉": "click", "🔑": "password", "🔐": "otp", "📱": "phone",
    "📞": "call", "⚠️": "warning", "⚠": "warning", "🚨": "urgent", "❗": "important",
    "✅": "verify", "❤️": "love", "❤": "love", "😊": "", "😂": "", "🍔": "food",
    "🎂": "birthday", "📚": "study", "⏰": "time",
}

BUILT_IN_EMOJI_TO_WORD = dict(EMOJI_TO_WORD)   # Step 21: admin rules are added on top

EMOJI_RE = re.compile(
    "[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F2FF"
    "\U0001F900-\U0001F9FF️‍]+"
)


def remove_emojis(text):
    return re.sub(r"\s{2,}", " ", EMOJI_RE.sub(" ", text)).strip()


def map_emojis_to_text(text):
    for emo in sorted(EMOJI_TO_WORD, key=len, reverse=True):
        word = EMOJI_TO_WORD[emo]
        text = text.replace(emo, f" {word} " if word else " ")
    return remove_emojis(text)
