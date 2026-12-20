# 🏛️ AI Petition Classification & Tracking System

Citizens submit local problems to the government as **text, photo or voice**.
The system extracts the content, **classifies the problem**, routes it to the
**responsible department**, and gives the citizen a **tracking ID**.
Government officials view petitions for their department (urgent first) and
update the status; citizens track progress anytime.

Built by [Kanagavel B](https://kanagavelsaii.github.io/portfolio/) —
B.Tech AI & Data Science, M.E. CSE (pursuing).

## ▶ Live Demo

**Try it in your browser (no installation):**
https://kanagavelsaii.github.io/portfolio/petition-demo.html

The demo runs the classification + ML prioritisation logic in JavaScript
with browser-local storage, so anyone can test citizen/officer flows from a
phone. This repository contains the full Python/FastAPI version with a real
database, OCR/voice extraction, and secure accounts.

Demo logins: citizen — any username with the same username as password;
officer — select a department username (e.g. `water`) with password
`department@1234`.

## Problem

People in villages and towns face local problems — no drinking water, damaged
roads, power cuts, garbage, drainage — and submit petitions to the government
in many forms: handwritten letters, photos, voice notes, typed text. Manual
sorting is slow, petitions reach the wrong department, urgent problems wait in
the same queue as routine ones, and citizens never learn what happened to
their petition.

## Solution

```
Citizen ── text / photo / voice ──▶ Content extraction (OCR / speech-to-text)
                                          │
                                          ▼
                              AI classification
                        category · department · urgency · sentiment · ML priority (P1–P4)
                                          │
                    ┌─────────────────────┴─────────────────────┐
                    ▼                                           ▼
        Official dashboard                        Citizen tracking
        (department-wise, urgent first,           (tracking ID + full
         status updates with notes)                status history)
```

## Features

- **Multi-modal input** — typed text (English/Tamil), photo of a written
  petition or problem (OCR with Tesseract, eng+tam), voice note
  (speech-to-text with Whisper, auto language detection)
- **Automatic classification** into 10 categories — Water Supply, Roads &
  Transport, Electricity, Sanitation & Waste, Health, Education, Agriculture,
  Land & Revenue, Law & Order, Welfare & Pension — each mapped to the
  responsible government department (e.g. Electricity → TANGEDCO)
- **ML prioritisation with sentiment analysis** — every petition gets a
  priority score (0–100) and label (**P1 Critical → P4 Low**) from a
  transparent weighted model over extracted features: urgency keywords,
  sentiment intensity (lexicon-based polarity, English + Tamil), category
  severity, people affected, and problem duration. The official dashboard
  sorts by priority score, and each score carries human-readable reasons
  (e.g. *"very negative sentiment (+18); whole community affected (+10)"*)
  so officials can see *why* a petition ranks first
- **Citizen tracking** — every petition gets a tracking ID (`PET-XXXXXX`)
  with a full status history: Submitted → Under Review → In Progress →
  Resolved / Rejected
- **Citizen login** — register/login, submit petitions, and see **My
  Petitions** with live status (guests can still submit + track by ID)
- **Official login** — officials register with their department and only see
  and update petitions routed to that department (role-based access control,
  salted PBKDF2 password hashing, server-side session tokens, and
  forgot-password reset links — single-use, 30-minute expiry, hashed at
  rest, all sessions invalidated on reset)
- **Official dashboard** — department petitions sorted by ML priority score,
  update status with a note the citizen can see
- **Graceful degradation** — OCR/speech engines are optional; without them
  the petition is still accepted from the typed description and the
  extraction status is recorded
- **Stats API** — petitions by status, category and department

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python, FastAPI |
| Classification | Keyword-scoring NLP classifier (English + Tamil), swappable for ML/LLM |
| Photo extraction | Tesseract OCR (`pytesseract`, eng+tam) — optional |
| Voice extraction | OpenAI Whisper — optional |
| Database | SQLite |
| Frontend | HTML/CSS/JavaScript (served by FastAPI) |

## Demo Official Logins

Officials log in with a simple department username and a common password —
no government email needed:

| Username | Department | Password |
|---|---|---|
| `water` | TWAD Board / Municipal Water Supply | `department@1234` |
| `electricity` | TANGEDCO (Electricity Board) | `department@1234` |
| `health` | Health Department / Government Hospital | `department@1234` |
| `roads` | Highways Department / Municipality | `department@1234` |
| `sanitation` | Municipality / Panchayat (Sanitation) | `department@1234` |
| `education` | School Education Department | `department@1234` |
| `agriculture` | Agriculture Department | `department@1234` |
| `revenue` | Revenue Department / Taluk Office | `department@1234` |
| `police` | Police Department | `department@1234` |
| `welfare` | Social Welfare Department | `department@1234` |
| `collector` | District Collectorate (Grievance Cell) | `department@1234` |

Citizens (demo): type any username and use the **same username as the
password** (e.g. username `kanagavel`, password `kanagavel`) — the account
is created automatically on first login. Citizens can also register with
email and a real password, or submit as guests. In production, disable
demo mode so citizens must use real passwords.
**Production warning:** a common known password is only for demos — set
`DEMO_MODE=0`, remove demo accounts, and give each official a unique
password before real deployment.

## Run Locally

```bash
git clone https://github.com/KanagavelSaii/ai-petition-classifier.git
cd ai-petition-classifier
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000 — submit a petition, track it, and use the
official dashboard. API docs at http://127.0.0.1:8000/docs.

Optional engines:

```bash
# Photo OCR (plus system package: tesseract-ocr with eng+tam)
pip install pytesseract Pillow
# Voice transcription
pip install openai-whisper
```

## API

| Method | Endpoint | Who | Purpose |
|---|---|---|---|
| POST | `/api/petitions` | Citizen | Submit petition (text/photo/voice, multipart form) |
| GET | `/api/petitions/{tracking_id}` | Citizen | Track status + history |
| GET | `/api/official/petitions?department=&status=` | Official | List petitions, urgent first |
| PATCH | `/api/official/petitions/{tracking_id}` | Official | Update status + note |
| POST | `/api/auth/register` | Citizen/Official | Create account (officials choose department) |
| POST | `/api/auth/login` | Citizen/Official | Login, returns bearer token |
| POST | `/api/auth/forgot-password` | Citizen/Official | Request reset link (30 min, single use) |
| POST | `/api/auth/reset-password` | Citizen/Official | Set new password with reset token |
| GET | `/api/my-petitions` | Citizen (login) | My submitted petitions |
| GET | `/api/stats` | Anyone | Counts by status/category/department |

Example response:

```json
{
  "message": "Petition submitted successfully",
  "tracking_id": "PET-A1B2C3",
  "category": "Water Supply",
  "department": "TWAD Board / Municipal Water Supply",
  "urgency": "Medium",
  "sentiment": "Negative",
  "priority_score": 57,
  "priority_label": "P2 High",
  "priority_reasons": "negative sentiment (+12); Water Supply severity (+18); 50 families affected (+8); problem for 5 days (+2)",
  "status": "Submitted"
}
```

### Password-reset email

Set these environment variables and reset tokens are emailed from your
sender address (e.g. `AI Petition System <noreply@yourdomain.in>`):

```bash
SMTP_HOST=smtp.gmail.com        # or Amazon SES / SendGrid / Resend SMTP
SMTP_PORT=587
SMTP_USERNAME=your-mail-account
SMTP_PASSWORD=app-password      # never commit this
MAIL_FROM="AI Petition System <noreply@yourdomain.in>"
APP_URL=https://your-deployed-app-url
DEMO_MODE=0
```

Without SMTP configured, local demo mode shows the token on screen instead
so the flow can be tested. Never enable demo mode in production.

## Tests

```bash
python tests/test_classifier.py
```

11 category cases (including Tamil) + urgency + priority ranking + fallback — all passing.

## Project Structure

```
app/
  main.py         FastAPI routes (citizen + official + stats)
  classifier.py   Category / department / urgency classification
  prioritizer.py  Sentiment analysis + ML priority score (P1–P4) with reasons
  auth.py         Citizen + official accounts, password hashing, sessions
  mailer.py       Password-reset email via SMTP (env-configured)
  extractors.py   Photo OCR + voice speech-to-text (optional engines)
  database.py     SQLite storage + status history
  static/
    index.html    Citizen submit/track + official dashboard UI
tests/
  test_classifier.py
sample_data/
  petitions.json
```

## Roadmap

- [ ] Replace keyword classifier with a trained ML model (TF-IDF + Logistic
      Regression) and measure accuracy on labelled petitions
- [ ] LLM-based summarisation and department routing with evaluation set
- [ ] SMS/WhatsApp status notifications to citizens
- [ ] Deploy on AWS (EC2/Lambda + RDS) with CI/CD via GitHub Actions
- [ ] Duplicate-petition detection for the same local problem

## Author

**Kanagavel B** — [Portfolio](https://kanagavelsaii.github.io/portfolio/) ·
[GitHub](https://github.com/KanagavelSaii) ·
[LinkedIn](https://www.linkedin.com/in/kanagavel-sai/)
