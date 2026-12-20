"""AI Petition Classification & Tracking System — FastAPI backend.

Two kinds of login:
- Citizens register/login, submit petitions (text/photo/voice), and see
  "My Petitions" with live status. Guests can also submit and track by ID.
- Officials register/login with their department; they only see and update
  petitions routed to that department, sorted by ML priority score.

Run:  uvicorn app.main:app --reload
Docs: http://127.0.0.1:8000/docs
"""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import auth, database, mailer
from .classifier import CATEGORIES, classify
from .extractors import extract_from_photo, extract_from_voice

app = FastAPI(title="AI Petition Classification System", version="1.1.0")
STATIC = Path(__file__).resolve().parent / "static"
DEPARTMENTS = sorted({dept for dept, _ in CATEGORIES.values()}
                     | {"District Collectorate (Grievance Cell)"})

database.init_db()
auth.init_auth()
if os.getenv("DEMO_MODE", "1") == "1":
    # Demo official accounts: one per department, common password
    # "department@1234" (see README). Disable with DEMO_MODE=0 in production.
    auth.seed_demo_officials(DEPARTMENTS)


# ---------------------------------------------------------------- helpers
def current_user(authorization: str | None) -> dict | None:
    if authorization and authorization.lower().startswith("bearer "):
        return auth.user_for_token(authorization[7:].strip())
    return None


def require_user(authorization: str | None, role: str | None = None) -> dict:
    user = current_user(authorization)
    if user is None:
        raise HTTPException(401, "Please log in first.")
    if role and user["role"] != role:
        raise HTTPException(403, f"This area is for {role}s only.")
    return user


# ------------------------------------------------------------------- pages
@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/api/demo-officials")
def demo_officials():
    """Demo-only: list ready-made official logins for evaluators."""
    if os.getenv("DEMO_MODE", "1") != "1":
        raise HTTPException(404, "Demo mode is off.")
    return auth.seed_demo_officials(DEPARTMENTS)


@app.get("/api/departments")
def departments():
    return DEPARTMENTS


# -------------------------------------------------------------------- auth
class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str
    role: str = "citizen"           # citizen | official
    department: str | None = None   # required for officials
    phone: str | None = None


class LoginRequest(BaseModel):
    email: str
    password: str


@app.post("/api/auth/register")
def register(req: RegisterRequest):
    try:
        user = auth.register(req.name, req.email, req.password, req.role,
                             req.department, req.phone)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    token, user = auth.login(req.email, req.password)
    return {"token": token, "user": user}


@app.post("/api/auth/login")
def login(req: LoginRequest):
    """Citizens: email + password, or demo username where password = username.
    Officials: department username (e.g. "water") + common password."""
    try:
        token, user = auth.login(req.email, req.password)
    except ValueError:
        if os.getenv("DEMO_MODE", "1") != "1":
            raise HTTPException(401, "invalid username/email or password")
        try:
            token, user = auth.demo_citizen_login(req.email, req.password)
        except ValueError as exc:
            raise HTTPException(401, str(exc))
    return {"token": token, "user": user}


@app.post("/api/auth/logout")
def logout(authorization: str | None = Header(None)):
    if authorization and authorization.lower().startswith("bearer "):
        auth.logout(authorization[7:].strip())
    return {"message": "Logged out"}


class ForgotPasswordRequest(BaseModel):
    email: str


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str


@app.post("/api/auth/forgot-password")
def forgot_password(req: ForgotPasswordRequest):
    """Request a password-reset link (valid 30 minutes, single use).

    Production: email the link via SMTP. Demo mode (DEMO_MODE=1, default for
    local runs) returns the token in the response so the flow can be tested
    without a mail server. The message is identical for unknown emails.
    """
    token = auth.request_password_reset(req.email)
    emailed = False
    if token:
        try:
            emailed = mailer.send_reset_email(req.email, token)
        except Exception:
            emailed = False  # never leak mail-server errors to the caller
    response = {"message": "If an account exists for this email, "
                           "a password reset link has been sent."}
    if token and not emailed and os.getenv("DEMO_MODE", "1") == "1":
        response["demo_reset_token"] = token
        response["demo_note"] = "Demo mode (no SMTP configured): in production this token is emailed, never returned."
    return response


@app.post("/api/auth/reset-password")
def reset_password(req: ResetPasswordRequest):
    try:
        auth.reset_password(req.token, req.new_password)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    return {"message": "Password updated. Please log in with your new password."}


@app.get("/api/auth/me")
def me(authorization: str | None = Header(None)):
    return require_user(authorization)


# ---------------------------------------------------------------- citizens
@app.post("/api/petitions")
async def submit_petition(
    citizen_name: str = Form(""),
    phone: str = Form(""),
    location: str = Form(""),
    description: str = Form(""),
    photo: UploadFile | None = File(None),
    voice: UploadFile | None = File(None),
    authorization: str | None = Header(None),
):
    """Submit a petition as text, photo and/or voice.
    Logged-in citizens have it saved under My Petitions automatically."""
    user = current_user(authorization)
    if user and user["role"] == "official":
        raise HTTPException(403, "Officials cannot submit petitions. Use a citizen account.")
    name = citizen_name.strip() or (user["name"] if user else "")
    if not name:
        raise HTTPException(422, "Please enter your name or log in.")

    input_type, extracted_text, extraction_status = "text", "", "typed_text"
    if photo is not None and photo.filename:
        input_type = "photo"
        extracted_text, extraction_status = extract_from_photo(await photo.read())
    elif voice is not None and voice.filename:
        input_type = "voice"
        extracted_text, extraction_status = extract_from_voice(
            await voice.read(), voice.filename)

    full_text = " ".join(t for t in [description.strip(), extracted_text] if t)
    if not full_text:
        raise HTTPException(
            422, "Please type your problem, or upload a readable photo/voice note.")

    result = classify(full_text)
    petition = database.create_petition({
        "citizen_name": name,
        "phone": phone or (user["phone"] if user else None),
        "location": location or None,
        "input_type": input_type,
        "raw_text": description or None,
        "extracted_text": extracted_text or None,
        "extraction_status": extraction_status,
        "category": result.category,
        "department": result.department,
        "urgency": result.urgency,
        "sentiment": result.sentiment,
        "sentiment_score": result.sentiment_score,
        "priority_score": result.priority_score,
        "priority_label": result.priority_label,
        "priority_reasons": "; ".join(result.priority_reasons),
        "confidence": result.confidence,
        "summary": result.summary,
        "user_id": user["id"] if user else None,
    })
    return {
        "message": "Petition submitted successfully",
        "tracking_id": petition["tracking_id"],
        "category": petition["category"],
        "department": petition["department"],
        "urgency": petition["urgency"],
        "sentiment": petition["sentiment"],
        "priority_score": petition["priority_score"],
        "priority_label": petition["priority_label"],
        "priority_reasons": petition["priority_reasons"],
        "status": petition["status"],
    }


@app.get("/api/my-petitions")
def my_petitions(authorization: str | None = Header(None)):
    """Citizen: petitions submitted from my account."""
    user = require_user(authorization, role="citizen")
    return database.list_user_petitions(user["id"])


@app.get("/api/petitions/{tracking_id}")
def track_petition(tracking_id: str):
    """Anyone with the tracking ID can check status."""
    petition = database.get_petition(tracking_id.upper())
    if petition is None:
        raise HTTPException(404, "Petition not found. Check your tracking ID.")
    return petition


# ---------------------------------------------------------------- officials
@app.get("/api/official/petitions")
def official_list(status: str | None = None,
                  authorization: str | None = Header(None)):
    """Official: petitions routed to MY department, highest priority first."""
    user = require_user(authorization, role="official")
    return database.list_petitions(department=user["department"], status=status)


class StatusUpdate(BaseModel):
    status: str
    note: str | None = None


@app.patch("/api/official/petitions/{tracking_id}")
def official_update(tracking_id: str, update: StatusUpdate,
                    authorization: str | None = Header(None)):
    """Official: update status (only for my department's petitions)."""
    user = require_user(authorization, role="official")
    petition = database.get_petition(tracking_id.upper())
    if petition is None:
        raise HTTPException(404, "Petition not found.")
    if petition["department"] != user["department"]:
        raise HTTPException(
            403, f"This petition belongs to {petition['department']}, not your department.")
    try:
        return database.update_status(tracking_id.upper(), update.status, update.note)
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@app.get("/api/stats")
def get_stats():
    return database.stats()
