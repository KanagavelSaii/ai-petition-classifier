"""Clean messy petition text before classification.

Petitions come from typed text, photo OCR and voice transcription, so the
same complaint can arrive as "WATER_SUPPLY", "street/light not working" or
with zero-width characters copied from other apps. Keyword matching missed
those forms (for example "WATER_SUPPLY" was classified as Roads, because
"_" is a word character and blocked the word-boundary match on "water").

`clean_text` normalises the text once, in one place, so the classifier and
the prioritiser both score the same cleaned string. Tamil text and numbers
are preserved; only spacing, case and separator characters change.
"""
from __future__ import annotations

import re
import unicodedata

_ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\ufeff"), None)
_SMART_QUOTES = {"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"'}
_SEPARATORS = re.compile(r"[_/\\|]+")
_SPACE_BEFORE_PUNCT = re.compile(r"\s+([,.!?;:])")
_REPEATED_BANG = re.compile(r"!{4,}")
_REPEATED_QUESTION = re.compile(r"\?{2,}")


def clean_text(text: str | None) -> str:
    """Return a lower-case, single-spaced version of petition text."""
    if not text:
        return ""
    cleaned = unicodedata.normalize("NFC", text)
    cleaned = cleaned.translate(_ZERO_WIDTH)
    for smart, plain in _SMART_QUOTES.items():
        cleaned = cleaned.replace(smart, plain)
    cleaned = _SEPARATORS.sub(" ", cleaned)
    # Keep up to three "!" — the prioritiser reads them as emotion.
    cleaned = _REPEATED_BANG.sub("!!!", cleaned)
    cleaned = _REPEATED_QUESTION.sub("?", cleaned)
    cleaned = _SPACE_BEFORE_PUNCT.sub(r"\1", cleaned)
    return " ".join(cleaned.lower().split())
