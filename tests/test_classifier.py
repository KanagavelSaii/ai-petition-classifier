"""Classifier tests — run with: python -m pytest tests/ -v
(or plain: python tests/test_classifier.py)"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.classifier import classify

CASES = [
    ("No drinking water supply in our street for 5 days, pipeline leakage near the tank",
     "Water Supply"),
    ("Big pothole on the main road causing accidents near the bus stop",
     "Roads & Transport"),
    ("Street light not working and frequent power cut in our area",
     "Electricity"),
    ("Garbage not collected, drainage blocked and bad smell near houses",
     "Sanitation & Waste"),
    ("Government hospital has no doctor and medicine shortage",
     "Health"),
    ("School teacher absent, students suffering, scholarship pending",
     "Education"),
    ("Farmers need fertilizer and irrigation water for crop",
     "Agriculture"),
    ("Encroachment on our land, patta transfer pending in taluk office",
     "Land & Revenue"),
    ("Theft and illegal liquor sale near our street, police not responding",
     "Law & Order"),
    ("Old age pension and ration card not received",
     "Welfare & Pension"),
    ("எங்கள் தெருவில் குடிநீர் வரவில்லை, குழாய் உடைந்துள்ளது",
     "Water Supply"),
]


def test_categories():
    for text, expected in CASES:
        result = classify(text)
        assert result.category == expected, (
            f"{text!r} -> {result.category} (expected {expected})")
        assert result.department
        assert 0.0 <= result.confidence <= 1.0


def test_urgency():
    urgent = classify("Emergency! Electric shock danger, transformer wire collapsed on road, accident happened")
    assert urgent.urgency in ("High", "Critical")
    calm = classify("Request to repair the school classroom bench")
    assert calm.urgency == "Low"


def test_priority_ranking():
    critical = classify(
        "Emergency! Transformer wire collapsed on road, electric shock danger, "
        "accident happened, whole street suffering for 10 days, very dangerous")
    medium = classify(
        "No drinking water supply for 5 days, 50 families suffering, pipeline leakage")
    low = classify("Kindly request to repair the school classroom bench, thank you")
    assert critical.priority_score > medium.priority_score > low.priority_score
    assert critical.priority_label in ("P1 Critical", "P2 High")
    assert low.priority_label in ("P3 Medium", "P4 Low")
    assert critical.sentiment in ("Negative", "Very Negative")
    assert critical.sentiment_score < low.sentiment_score
    assert critical.priority_reasons  # explainable score


def test_unknown_is_general():
    result = classify("Hello, I want to meet the officer")
    assert result.category == "General"


if __name__ == "__main__":
    test_categories()
    test_urgency()
    test_priority_ranking()
    test_unknown_is_general()
    print(f"All tests passed ({len(CASES)} category cases + urgency + priority ranking + fallback)")
    for text, _ in CASES:
        r = classify(text)
        print(f"[{r.priority_label:11} {r.priority_score:3}/100] {r.category:20} -> {r.department}  (sentiment {r.sentiment} {r.sentiment_score})")
