"""User accounts: citizen login and official login.

- Citizens register with name/email/password, submit petitions and see
  "My Petitions" with live status.
- Officials register with their department; they only see and update
  petitions routed to that department.
- Passwords are hashed with PBKDF2-HMAC-SHA256 (salted). Sessions are
  random bearer tokens stored server-side, so logout truly revokes access.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "petitions.db"
ROLES = ("citizen", "official")
SESSION_DAYS = 7


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _now() -> datetime:
    return datetime.now(timezone.utc)


def init_auth() -> None:
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('citizen', 'official')),
                department TEXT,
                phone TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id),
                expires_at TEXT NOT NULL
            )
            """
        )
        # Officials log in with a simple username (e.g. "water")
        user_columns = [r["name"] for r in conn.execute("PRAGMA table_info(users)")]
        if user_columns and "username" not in user_columns:
            conn.execute("ALTER TABLE users ADD COLUMN username TEXT")
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username ON users(username)")
        # Link petitions to the citizen account that submitted them
        columns = [r["name"] for r in conn.execute("PRAGMA table_info(petitions)")]
        if columns and "user_id" not in columns:
            conn.execute("ALTER TABLE petitions ADD COLUMN user_id INTEGER REFERENCES users(id)")


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200_000)
    return f"pbkdf2${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _scheme, salt_hex, digest_hex = stored.split("$")
    except ValueError:
        return False
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), bytes.fromhex(salt_hex), 200_000)
    return hmac.compare_digest(digest.hex(), digest_hex)


def register(name: str, email: str, password: str, role: str,
             department: str | None = None, phone: str | None = None) -> dict:
    if role not in ROLES:
        raise ValueError("role must be 'citizen' or 'official'")
    if len(password) < 6:
        raise ValueError("password must be at least 6 characters")
    if role == "official" and not department:
        raise ValueError("officials must choose their department")
    email = email.strip().lower()
    with _connect() as conn:
        if conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone():
            raise ValueError("an account with this email already exists")
        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash, role, department, phone, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (name, email, hash_password(password), role,
             department if role == "official" else None, phone,
             _now().isoformat(timespec="seconds")),
        )
        user_id = cur.lastrowid
    return _public_user(user_id)


def login(identifier: str, password: str) -> tuple[str, dict]:
    """Log in with email (citizens) or username (officials, e.g. "water")."""
    identifier = identifier.strip().lower()
    with _connect() as conn:
        _init_username_column(conn)
        row = conn.execute(
            "SELECT * FROM users WHERE email = ? OR username = ?",
            (identifier, identifier)).fetchone()
        if row is None or not verify_password(password, row["password_hash"]):
            raise ValueError("invalid username/email or password")
        token = secrets.token_urlsafe(32)
        expires = (_now() + timedelta(days=SESSION_DAYS)).isoformat(timespec="seconds")
        conn.execute("INSERT INTO sessions (token, user_id, expires_at) VALUES (?, ?, ?)",
                     (token, row["id"], expires))
        user_id = row["id"]
    return token, _public_user(user_id)


def logout(token: str) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))


def user_for_token(token: str | None) -> dict | None:
    if not token:
        return None
    with _connect() as conn:
        row = conn.execute(
            "SELECT user_id, expires_at FROM sessions WHERE token = ?", (token,)
        ).fetchone()
        if row is None:
            return None
        if datetime.fromisoformat(row["expires_at"]) < _now():
            conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
            return None
        user_id = row["user_id"]
    return _public_user(user_id)


def _init_username_column(conn: sqlite3.Connection) -> None:
    columns = [r["name"] for r in conn.execute("PRAGMA table_info(users)")]
    if columns and "username" not in columns:
        conn.execute("ALTER TABLE users ADD COLUMN username TEXT")
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username ON users(username)")


def _public_user(user_id: int) -> dict:
    with _connect() as conn:
        row = conn.execute(
            "SELECT id, name, email, username, role, department, phone FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    return dict(row)


# ---------------------------------------------------------- forgot password
RESET_MINUTES = 30


def _init_reset_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS password_resets (
            token_hash TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id),
            expires_at TEXT NOT NULL,
            used INTEGER NOT NULL DEFAULT 0
        )
        """
    )


def request_password_reset(email: str) -> str | None:
    """Create a single-use reset token (valid 30 minutes).

    Returns the raw token to email to the user, or None if no account exists.
    Only the token's SHA-256 hash is stored, so a database leak does not
    expose usable reset links. Callers should respond identically whether
    or not the account exists, to avoid revealing registered emails.
    """
    email = email.strip().lower()
    with _connect() as conn:
        _init_reset_table(conn)
        row = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if row is None:
            return None
        token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        expires = (_now() + timedelta(minutes=RESET_MINUTES)).isoformat(timespec="seconds")
        conn.execute(
            "INSERT INTO password_resets (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
            (token_hash, row["id"], expires),
        )
    return token


def reset_password(token: str, new_password: str) -> None:
    """Set a new password using a reset token; invalidates all sessions."""
    if len(new_password) < 6:
        raise ValueError("password must be at least 6 characters")
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    with _connect() as conn:
        _init_reset_table(conn)
        row = conn.execute(
            "SELECT user_id, expires_at, used FROM password_resets WHERE token_hash = ?",
            (token_hash,),
        ).fetchone()
        if row is None or row["used"]:
            raise ValueError("reset link is invalid or already used")
        if datetime.fromisoformat(row["expires_at"]) < _now():
            raise ValueError("reset link has expired — request a new one")
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (hash_password(new_password), row["user_id"]),
        )
        conn.execute(
            "UPDATE password_resets SET used = 1 WHERE token_hash = ?", (token_hash,))
        # Log out everywhere: old sessions must not survive a password reset
        conn.execute("DELETE FROM sessions WHERE user_id = ?", (row["user_id"],))


# ------------------------------------------------------- demo official logins
# For demos/placement presentation only: one ready-made official account per
# department with a common password, so anyone evaluating the project can log
# in as an official without registering. Disable in production (DEMO_MODE=0)
# and give every official a unique password.
DEMO_OFFICIAL_PASSWORD = "department@1234"


# Simple official usernames — just type the department's short name.
DEMO_OFFICIAL_USERNAMES = {
    "TWAD Board / Municipal Water Supply": "water",
    "Highways Department / Municipality": "roads",
    "TANGEDCO (Electricity Board)": "electricity",
    "Municipality / Panchayat (Sanitation)": "sanitation",
    "Health Department / Government Hospital": "health",
    "School Education Department": "education",
    "Agriculture Department": "agriculture",
    "Revenue Department / Taluk Office": "revenue",
    "Police Department": "police",
    "Social Welfare Department": "welfare",
    "District Collectorate (Grievance Cell)": "collector",
}


def seed_demo_officials(departments: list[str]) -> list[dict]:
    """Create demo official accounts (idempotent).

    Officials log in with a simple username (e.g. "water") and the common
    password "department@1234" — no government email needed.
    """
    accounts = []
    with _connect() as conn:
        _init_username_column(conn)
        for department in departments:
            username = DEMO_OFFICIAL_USERNAMES.get(
                department, department.split()[0].lower())
            email = f"{username}@demo.local"  # internal only, not used to log in
            existing = conn.execute(
                "SELECT id FROM users WHERE username = ?", (username,)).fetchone()
            if not existing:
                conn.execute(
                    "INSERT INTO users (name, email, username, password_hash,"
                    " role, department, phone, created_at)"
                    " VALUES (?, ?, ?, ?, 'official', ?, NULL, ?)",
                    (f"{department} Officer", email, username,
                     hash_password(DEMO_OFFICIAL_PASSWORD), department,
                     _now().isoformat(timespec="seconds")),
                )
            accounts.append({"username": username, "department": department,
                             "password": DEMO_OFFICIAL_PASSWORD})
    return accounts


def demo_citizen_login(username: str, password: str) -> tuple[str, dict]:
    """Demo-only citizen login: password is the same as the username.

    Example: username "kanagavel", password "kanagavel". The account is
    created automatically on first login. This is only to make demos easy
    for common people — in production citizens must set a real password
    (register flow) and DEMO_MODE must be off.
    """
    username = username.strip().lower()
    if not username or password != username:
        raise ValueError("for demo citizen login, password must be the same "
                         "as your username")
    with _connect() as conn:
        _init_username_column(conn)
        row = conn.execute("SELECT id FROM users WHERE username = ?",
                           (username,)).fetchone()
        if row is None:
            conn.execute(
                "INSERT INTO users (name, email, username, password_hash,"
                " role, department, phone, created_at)"
                " VALUES (?, ?, ?, ?, 'citizen', NULL, NULL, ?)",
                (username.title(), f"{username}@demo.local", username,
                 hash_password(password),
                 _now().isoformat(timespec="seconds")),
            )
    return login(username, password)
