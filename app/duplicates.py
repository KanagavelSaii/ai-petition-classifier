"""Near-duplicate petition detection.

Citizens often report the same issue twice in slightly different words.
Flagging likely duplicates before an officer starts work saves a second
visit for the same pothole, leak or street light.

Simple token-overlap (Jaccard) similarity: no API keys, works for English
and Tamil text, and easy to explain in an interview. Swap for embeddings
later if the petition volume grows.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

# Words that carry no issue information; dropping them stops two unrelated
# petitions looking similar just because both say "please help in our area".
STOP_WORDS = {
    "a", "an", "the", "in", "on", "at", "of", "to", "for", "and", "or",
    "is", "are", "was", "were", "our", "my", "we", "please", "sir",
    "madam", "help", "near", "area", "street",
}

DEFAULT_THRESHOLD = 0.6


@dataclass
class DuplicateMatch:
    index: int          # position of the existing petition in the list
    text: str           # the existing petition text
    similarity: float   # 0.0-1.0 token overlap


def _tokens(text: str) -> set[str]:
    words = re.findall(r"[^\W_]+", text.lower(), flags=re.UNICODE)
    return {w for w in words if w not in STOP_WORDS}


def similarity(first: str, second: str) -> float:
    """Jaccard similarity of the meaningful words in two petitions."""
    a, b = _tokens(first), _tokens(second)
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def find_duplicates(
    new_text: str,
    existing_texts: list[str],
    threshold: float = DEFAULT_THRESHOLD,
) -> list[DuplicateMatch]:
    """Return existing petitions that look like the same issue, best first."""
    matches = [
        DuplicateMatch(index=i, text=text, similarity=round(similarity(new_text, text), 3))
        for i, text in enumerate(existing_texts)
    ]
    return sorted(
        (m for m in matches if m.similarity >= threshold),
        key=lambda m: m.similarity,
        reverse=True,
    )
