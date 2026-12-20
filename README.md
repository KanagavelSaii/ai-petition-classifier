# AI Petition Classifier

A small web app for government petitions. Citizens submit a problem as
text, a photo, or a voice note. The app reads the content, figures out
which department should handle it, and gives a tracking ID. Officials
log in to their department dashboard and update the status.

I built this because in my area people still give written petitions at
the taluk/municipality office and then have no idea what happened to
them. Urgent problems (no water, fallen electric wire) also wait in the
same queue as small requests. So the app also gives every petition a
priority score, P1 to P4, based on sentiment and a few other signals,
and the official dashboard sorts by that.

**Live demo:** https://kanagavelsaii.github.io/portfolio/petition-demo.html
(the demo runs in the browser with local storage; this repo is the full
Python version)

## What it does

- Submit petition as text (English/Tamil), photo, or voice
- Photo text is extracted with Tesseract OCR (eng+tam), voice with
  Whisper. Both are optional — if they're not installed the petition is
  still accepted from the typed description
- Classifies into 10 categories (water, electricity, roads, sanitation,
  health, education, agriculture, land/revenue, police, welfare) and
  maps each to the department, e.g. electricity -> TANGEDCO
- Priority score 0-100 with reasons, so the officer can see why a
  petition is ranked first. It uses sentiment (negative words like
  "suffering", "dangerous"), urgency keywords, category, how many
  people are affected, and how long the problem has existed
- Citizens can register and see their petitions, or submit as guest and
  track with the ID
- Officials only see their own department's petitions

## Demo logins

Officer login is a dropdown on the login page — pick a department
username like `water`, `electricity`, `health` and use the common
password `department@1234`. Citizen demo login is any username with the
same username as password. This is only for demo; for real use I'd turn
off demo mode (`DEMO_MODE=0`) and give proper passwords.

Forgot password works with a reset token (30 min, single use). If SMTP
env vars are set it emails the token, otherwise demo mode shows it on
screen. See `app/mailer.py`.

## Running it

```
git clone https://github.com/KanagavelSaii/ai-petition-classifier.git
cd ai-petition-classifier
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000 — API docs are at /docs.

Optional, for photo/voice extraction:

```
pip install pytesseract Pillow   # also needs tesseract-ocr installed
pip install openai-whisper
```

## How it's built

- Python + FastAPI, SQLite for storage
- Classifier is keyword scoring (English + Tamil) in
  `app/classifier.py`. It's simple and transparent; I kept the
  interface small so I can replace it with a trained model later
- Priority/sentiment logic in `app/prioritizer.py`
- Auth in `app/auth.py` — PBKDF2 password hashing with salt, session
  tokens, role checks per department
- Frontend is plain HTML/CSS/JS in `app/static/index.html`, served by
  FastAPI. Light theme, Officer Login button at the top right

Main endpoints: `POST /api/petitions`, `GET /api/petitions/{id}` for
tracking, `GET /api/my-petitions`, `GET /api/official/petitions`,
`PATCH /api/official/petitions/{id}`, plus auth endpoints under
`/api/auth/`.

## Tests

```
python tests/test_classifier.py
```

Covers the 10 categories, a Tamil petition, urgency, and priority
ranking.

## TODO / next steps

- Train an actual ML classifier (TF-IDF + Logistic Regression) and
  measure accuracy instead of only keywords
- Deploy the backend properly (Render/AWS) with a real database
- SMS/WhatsApp notification when status changes
- Detect duplicate petitions for the same problem

## About me

Kanagavel B — B.Tech AI & Data Science, doing M.E. CSE.
Portfolio: https://kanagavelsaii.github.io/portfolio/
