"""ML-style petition prioritisation using sentiment analysis + features.

Every petition gets a priority score (0-100) and label (P1 Critical ...
P4 Low) so officials handle the most serious problems first. The score is a
transparent weighted model over extracted features — the same feature vector
a trained model (e.g. Logistic Regression / Random Forest) would consume:

    priority = w1*urgency + w2*sentiment_intensity + w3*category_severity
             + w4*people_affected + w5*problem_duration

Sentiment analysis: lexicon-based polarity scoring (English + Tamil) with
intensity words ("very", "extremely", repeated complaints, exclamation).
Strongly negative sentiment = citizens are suffering / angry = higher
priority. The `reasons` list makes every score explainable to officials.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# --- Sentiment lexicons (word -> polarity weight) ---------------------------
NEGATIVE = {
    "suffering": 3, "suffer": 3, "worst": 3, "terrible": 3, "horrible": 3,
    "angry": 2, "anger": 2, "frustrated": 2, "frustration": 2, "helpless": 3,
    "dangerous": 3, "danger": 3, "fear": 2, "afraid": 2, "sick": 2, "ill": 2,
    "death": 4, "died": 4, "accident": 3, "injured": 3, "broken": 2,
    "damaged": 2, "not working": 2, "no response": 2, "ignored": 2,
    "pending": 1, "delay": 1, "problem": 1, "issue": 1, "complaint": 1,
    "dirty": 1, "smell": 1, "stinking": 2, "overflow": 2, "blocked": 2,
    "கஷ்டம்": 3, "பாதிப்பு": 2, "ஆபத்து": 3, "பிரச்சனை": 1, "புகார்": 1,
}
POSITIVE = {
    "thank": 2, "thanks": 2, "good": 1, "happy": 2, "request": 1,
    "kindly": 1, "please": 1, "நன்றி": 2, "தயவு": 1,
}
INTENSIFIERS = {"very": 1.5, "extremely": 2.0, "severely": 2.0, "totally": 1.5,
                "completely": 1.5, "மிகவும்": 1.5}

# How life-critical each category is (0-10)
CATEGORY_SEVERITY = {
    "Health": 10, "Water Supply": 9, "Law & Order": 9, "Electricity": 8,
    "Sanitation & Waste": 7, "Roads & Transport": 6, "Welfare & Pension": 6,
    "Agriculture": 5, "Education": 5, "Land & Revenue": 4, "General": 3,
}

PEOPLE_PATTERNS = [
    (r"\b(\d+)\s*(people|families|houses|students|children|residents)\b", "count"),
    (r"\b(whole village|entire village|whole street|entire street|whole area|entire area|all residents)\b", "community"),
    (r"\b(many people|many families|several families|public)\b", "many"),
]
DURATION_PATTERN = re.compile(r"\b(\d+)\s*(day|days|week|weeks|month|months)\b")


@dataclass
class Priority:
    score: int                 # 0-100
    label: str                 # P1 Critical | P2 High | P3 Medium | P4 Low
    sentiment: str             # Very Negative | Negative | Neutral | Positive
    sentiment_score: float     # -1.0 .. +1.0
    reasons: list[str] = field(default_factory=list)


def sentiment_analysis(text: str) -> tuple[str, float, float]:
    """Return (label, polarity -1..1, intensity 0..1)."""
    clean = " ".join((text or "").lower().split())
    neg = pos = 0.0
    for word, weight in NEGATIVE.items():
        pattern = rf"\b{re.escape(word)}\b" if word.isascii() else re.escape(word)
        neg += weight * min(len(re.findall(pattern, clean)), 3)
    for word, weight in POSITIVE.items():
        pattern = rf"\b{re.escape(word)}\b" if word.isascii() else re.escape(word)
        pos += weight * min(len(re.findall(pattern, clean)), 3)

    multiplier = 1.0
    for word, factor in INTENSIFIERS.items():
        if word in clean:
            multiplier = max(multiplier, factor)
    multiplier += 0.15 * min(clean.count("!"), 3)   # exclamation = emotion
    neg *= multiplier

    total = neg + pos
    polarity = round((pos - neg) / total, 2) if total else 0.0
    intensity = round(min(neg / 12.0, 1.0), 2)     # normalised suffering signal

    if polarity <= -0.6 and intensity >= 0.35:
        label = "Very Negative"
    elif polarity < -0.15:
        label = "Negative"
    elif polarity > 0.15:
        label = "Positive"
    else:
        label = "Neutral"
    return label, polarity, intensity


def prioritise(text: str, category: str, urgency_score: int) -> Priority:
    """Combine urgency, sentiment, severity, people affected and duration."""
    clean = " ".join((text or "").lower().split())
    sentiment, polarity, intensity = sentiment_analysis(text)
    reasons: list[str] = []

    # Feature 1: explicit urgency keywords (max 35)
    urgency_part = min(urgency_score * 5, 35)
    if urgency_part:
        reasons.append(f"urgency keywords (+{urgency_part})")

    # Feature 2: sentiment intensity — how much citizens are suffering (max 25)
    sentiment_part = round(intensity * 25)
    if sentiment_part:
        reasons.append(f"{sentiment.lower()} sentiment (+{sentiment_part})")

    # Feature 3: category severity (max 20)
    severity_part = CATEGORY_SEVERITY.get(category, 3) * 2
    reasons.append(f"{category} severity (+{severity_part})")

    # Feature 4: people affected (max 10)
    people_part = 0
    for pattern, kind in PEOPLE_PATTERNS:
        match = re.search(pattern, clean)
        if match:
            if kind == "count":
                people_part = min(int(match.group(1)) // 10 + 3, 10)
                reasons.append(f"{match.group(1)} {match.group(2)} affected (+{people_part})")
            elif kind == "community":
                people_part = 10
                reasons.append(f"whole community affected (+{people_part})")
            else:
                people_part = 6
                reasons.append(f"many people affected (+{people_part})")
            break

    # Feature 5: how long the problem has existed (max 10)
    duration_part = 0
    match = DURATION_PATTERN.search(clean)
    if match:
        amount, unit = int(match.group(1)), match.group(2)
        days = amount * (30 if unit.startswith("month") else 7 if unit.startswith("week") else 1)
        duration_part = min(days // 3 + 1, 10)
        reasons.append(f"problem for {amount} {unit} (+{duration_part})")

    score = min(urgency_part + sentiment_part + severity_part
                + people_part + duration_part, 100)
    label = ("P1 Critical" if score >= 70 else
             "P2 High" if score >= 50 else
             "P3 Medium" if score >= 30 else "P4 Low")
    return Priority(score=score, label=label, sentiment=sentiment,
                    sentiment_score=polarity, reasons=reasons)
