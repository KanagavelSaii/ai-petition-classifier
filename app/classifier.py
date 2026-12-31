"""Petition classification: category, department, urgency and sentiment.

A transparent keyword-scoring classifier (English + Tamil keywords) so the
project runs anywhere with no API keys. The scoring interface is deliberately
simple to swap for a trained ML model or an LLM later: `classify(text)` in,
structured result out.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .prioritizer import prioritise
from .text_cleaning import clean_text

# category -> (department, {keyword: weight})
CATEGORIES: dict[str, tuple[str, dict[str, int]]] = {
    "Water Supply": ("TWAD Board / Municipal Water Supply", {
        "water": 3, "drinking water": 4, "tap": 2, "pipeline": 3, "pipe": 2,
        "borewell": 3, "bore well": 3, "tank": 2, "leakage": 3, "leak": 2,
        "no water": 4, "water supply": 4, "தண்ணீர்": 3, "குடிநீர்": 4, "குழாய்": 2,
    }),
    "Roads & Transport": ("Highways Department / Municipality", {
        "road": 3, "pothole": 4, "street": 2, "bridge": 3, "bus": 2,
        "traffic": 2, "footpath": 3, "speed breaker": 3, "சாலை": 3, "பள்ளம்": 3,
    }),
    "Electricity": ("TANGEDCO (Electricity Board)", {
        "electricity": 4, "power cut": 4, "power": 2, "current": 2,
        "transformer": 4, "street light": 4, "streetlight": 4, "wire": 2,
        "voltage": 3, "மின்சாரம்": 4, "மின்வெட்டு": 4, "தெரு விளக்கு": 4,
    }),
    "Sanitation & Waste": ("Municipality / Panchayat (Sanitation)", {
        "garbage": 4, "waste": 3, "drainage": 4, "drain": 3, "sewage": 4,
        "toilet": 3, "dirty": 2, "smell": 2, "mosquito": 3, "குப்பை": 4,
        "சாக்கடை": 4, "கழிவு": 3,
    }),
    "Health": ("Health Department / Government Hospital", {
        "hospital": 4, "doctor": 3, "medicine": 3, "health": 3, "dengue": 4,
        "fever": 2, "ambulance": 4, "clinic": 3, "மருத்துவமனை": 4, "மருந்து": 3,
    }),
    "Education": ("School Education Department", {
        "school": 4, "teacher": 3, "student": 2, "college": 3, "scholarship": 4,
        "classroom": 3, "பள்ளி": 4, "ஆசிரியர்": 3, "மாணவர்": 2,
    }),
    "Agriculture": ("Agriculture Department", {
        "farmer": 3, "crop": 4, "farming": 3, "fertilizer": 4, "seed": 2,
        "irrigation": 4, "விவசாயம்": 4, "பயிர்": 4, "உரம்": 3,
    }),
    "Land & Revenue": ("Revenue Department / Taluk Office", {
        "land": 3, "patta": 4, "survey": 3, "encroachment": 4, "property": 2,
        "certificate": 2, "நிலம்": 3, "பட்டா": 4, "ஆக்கிரமிப்பு": 4,
    }),
    "Law & Order": ("Police Department", {
        "theft": 4, "robbery": 4, "crime": 3, "police": 3, "harassment": 4,
        "illegal": 2, "liquor": 3, "திருட்டு": 4, "காவல்": 3,
    }),
    "Welfare & Pension": ("Social Welfare Department", {
        "pension": 4, "ration": 4, "ration card": 4, "widow": 3, "disability": 3,
        "old age": 3, "ஓய்வூதியம்": 4, "ரேஷன்": 4,
    }),
}

URGENT_WORDS = {
    "urgent": 3, "emergency": 4, "immediately": 3, "danger": 4, "dangerous": 4,
    "accident": 4, "death": 4, "died": 4, "fire": 4, "flood": 4, "collapse": 4,
    "collapsed": 4, "electric shock": 5, "no water for": 3, "days": 1,
    "அவசரம்": 4, "ஆபத்து": 4, "விபத்து": 4,
}
NEGATIVE_WORDS = {
    "problem": 1, "issue": 1, "complaint": 1, "suffering": 2, "worst": 2,
    "not working": 2, "broken": 2, "damaged": 2, "pending": 1, "delay": 1,
    "no response": 2, "பிரச்சனை": 1, "புகார்": 1,
}


@dataclass
class Classification:
    category: str
    department: str
    urgency: str            # Low | Medium | High | Critical
    urgency_score: int
    sentiment: str          # Very Negative | Negative | Neutral | Positive
    sentiment_score: float  # -1.0 .. +1.0 polarity
    priority_score: int     # 0-100 ML priority score
    priority_label: str     # P1 Critical | P2 High | P3 Medium | P4 Low
    confidence: float       # 0..1 share of total category score
    matched_keywords: list[str] = field(default_factory=list)
    summary: str = ""
    priority_reasons: list[str] = field(default_factory=list)


def _score(text: str, keywords: dict[str, int]) -> tuple[int, list[str]]:
    total, matched = 0, []
    for kw, weight in keywords.items():
        # word-boundary match for ASCII, substring for Tamil script
        pattern = rf"\b{re.escape(kw)}\b" if kw.isascii() else re.escape(kw)
        hits = len(re.findall(pattern, text))
        if hits:
            total += weight * min(hits, 3)
            matched.append(kw)
    return total, matched


def classify(text: str) -> Classification:
    """Classify petition text into category + responsible department."""
    clean = clean_text(text)
    scores: dict[str, tuple[int, list[str]]] = {}
    for category, (_dept, keywords) in CATEGORIES.items():
        scores[category] = _score(clean, keywords)

    best_category = max(scores, key=lambda c: scores[c][0])
    best_score, matched = scores[best_category]
    total_score = sum(s for s, _ in scores.values())

    if best_score == 0:
        category, department, confidence = "General", "District Collectorate (Grievance Cell)", 0.0
    else:
        category = best_category
        department = CATEGORIES[best_category][0]
        confidence = round(best_score / total_score, 2) if total_score else 0.0

    urgency_score, _ = _score(clean, URGENT_WORDS)
    if urgency_score >= 7:
        urgency = "Critical"
    elif urgency_score >= 4:
        urgency = "High"
    elif urgency_score >= 2:
        urgency = "Medium"
    else:
        urgency = "Low"

    # ML prioritisation: sentiment analysis + urgency/severity/people/duration
    priority = prioritise(text, category, urgency_score)

    first_sentence = re.split(r"[.!?\n]", (text or "").strip())[0].strip()
    summary = (first_sentence[:140] + "…") if len(first_sentence) > 140 else first_sentence

    return Classification(
        category=category,
        department=department,
        urgency=urgency,
        urgency_score=urgency_score,
        sentiment=priority.sentiment,
        sentiment_score=priority.sentiment_score,
        priority_score=priority.score,
        priority_label=priority.label,
        priority_reasons=priority.reasons,
        confidence=confidence,
        matched_keywords=matched,
        summary=summary,
    )
