import re
import unicodedata

EMOJI_LETTERS = {
    "🅰": "A",
    "🅱": "B",
    "🅾": "O",
    "🅿": "P",
}

BUILT_IN_EMOJI_LETTERS = dict(EMOJI_LETTERS)   # Step 21: admin rules are added on top


def normalize_emoji_characters(message):
    for emoji, letter in EMOJI_LETTERS.items():
        message = message.replace(emoji, letter)

    message = re.sub(r"[\uFE0E\uFE0F]", "", message)
    message = unicodedata.normalize("NFKC", message)

    return message
