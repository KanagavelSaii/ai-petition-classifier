"""Text-cleaning tests — run with: python -m pytest tests/ -v
(or plain: python tests/test_text_cleaning.py)"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.classifier import classify
from app.text_cleaning import clean_text


def test_clean_text_normalises_messy_input():
    assert clean_text(None) == ""
    assert clean_text("  No    WATER_SUPPLY   for 5 days!!!  ") == \
        "no water supply for 5 days!!!"
    assert clean_text("street/light not working") == "street light not working"
    assert clean_text("power\u200bcut daily") == "powercut daily"
    assert clean_text("garbage , drainage blocked ??") == \
        "garbage, drainage blocked?"
    assert clean_text("எங்கள் தெருவில் குடிநீர் வரவில்லை") == \
        "எங்கள் தெருவில் குடிநீர் வரவில்லை"


def test_messy_petitions_classify_correctly():
    # Before cleaning, "WATER_SUPPLY" matched only "street" -> Roads.
    assert classify("WATER_SUPPLY stopped in our street").category == \
        "Water Supply"
    assert classify("street/light not working, power cut daily").category == \
        "Electricity"
    assert classify("எங்கள் தெருவில் குடிநீர் வரவில்லை").category == \
        "Water Supply"


if __name__ == "__main__":
    test_clean_text_normalises_messy_input()
    test_messy_petitions_classify_correctly()
    print("All text-cleaning tests passed")
