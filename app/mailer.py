"""Password-reset email sending (SMTP).

Configure via environment variables to send real email:
    SMTP_HOST      e.g. smtp.gmail.com / email-smtp.ap-south-1.amazonaws.com
    SMTP_PORT      587 (STARTTLS) or 465 (SSL)
    SMTP_USERNAME  login for the mail account
    SMTP_PASSWORD  app password / SMTP credential (never commit this)
    MAIL_FROM      sender shown to users, e.g.
                   "AI Petition System <noreply@yourdomain.in>"

Without SMTP configured, sending is skipped and the caller falls back to
demo mode (token shown on screen for local testing only).
"""
from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage


def smtp_configured() -> bool:
    return bool(os.getenv("SMTP_HOST") and os.getenv("SMTP_USERNAME")
                and os.getenv("SMTP_PASSWORD"))


def send_reset_email(to_email: str, token: str) -> bool:
    """Email the reset token. Returns True if sent, False if not configured."""
    if not smtp_configured():
        return False
    host = os.environ["SMTP_HOST"]
    port = int(os.getenv("SMTP_PORT", "587"))
    username = os.environ["SMTP_USERNAME"]
    password = os.environ["SMTP_PASSWORD"]
    sender = os.getenv("MAIL_FROM", username)
    app_url = os.getenv("APP_URL", "http://127.0.0.1:8000")

    msg = EmailMessage()
    msg["Subject"] = "Reset your AI Petition System password"
    msg["From"] = sender
    msg["To"] = to_email
    msg.set_content(
        "Hello,\n\n"
        "We received a request to reset your AI Petition System password.\n\n"
        f"Open {app_url}, tap 'Forgot password?', and enter this reset token:\n\n"
        f"    {token}\n\n"
        "The token is valid for 30 minutes and can be used once.\n"
        "If you did not request this, ignore this email — your password "
        "will not change.\n"
    )
    if port == 465:
        with smtplib.SMTP_SSL(host, port, timeout=20) as server:
            server.login(username, password)
            server.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=20) as server:
            server.starttls()
            server.login(username, password)
            server.send_message(msg)
    return True
