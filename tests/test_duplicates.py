"""Duplicate-detection tests — run with: python -m pytest tests/ -v
(or plain: python tests/test_duplicates.py)"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.duplicates import find_duplicates, similarity

EXISTING = [
    "No drinking water supply in our street for 5 days, pipeline leakage near the tank",
    "Big pothole on the main road causing accidents near the bus stop",
    "Garbage not collected for a week, drainage blocked and mosquito problem",
    "எங்கள் தெருவில் குடிநீர் வரவில்லை, குழாய் உடைந்துள்ளது",
]


def test_same_issue_different_words_is_flagged():
    matches = find_duplicates(
        "Drinking water supply stopped for 5 days, pipeline leakage near tank",
        EXISTING,
    )
    assert matches and matches[0].index == 0
    assert matches[0].similarity >= 0.6


def test_different_issue_is_not_flagged():
    assert find_duplicates("School teacher absent, scholarship pending", EXISTING) == []


def test_tamil_duplicate_is_flagged():
    matches = find_duplicates("குடிநீர் வரவில்லை, குழாய் உடைந்துள்ளது", EXISTING)
    assert matches and matches[0].index == 3


def test_empty_text_never_matches():
    assert similarity("", EXISTING[0]) == 0.0
    assert find_duplicates("", EXISTING) == []


def test_best_match_comes_first():
    matches = find_duplicates(EXISTING[1], EXISTING + [EXISTING[1]])
    assert matches[0].similarity == 1.0


if __name__ == "__main__":
    test_same_issue_different_words_is_flagged()
    test_different_issue_is_not_flagged()
    test_tamil_duplicate_is_flagged()
    test_empty_text_never_matches()
    test_best_match_comes_first()
    print("All duplicate-detection tests passed.")
