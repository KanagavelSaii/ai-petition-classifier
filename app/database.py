"""SQLite storage for petitions and status history."""
from __future__ import annotations

import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "petitions.db"

STATUSES = ["Submitted", "Under Review", "In Progress", "Resolved", "Rejected"]


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS petitions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tracking_id TEXT UNIQUE NOT NULL,
                citizen_name TEXT NOT NULL,
                phone TEXT,
                location TEXT,
                input_type TEXT NOT NULL,          -- text | photo | voice
                raw_text TEXT,
                extracted_text TEXT,
                extraction_status TEXT,
                category TEXT,
                department TEXT,
                urgency TEXT,
                sentiment TEXT,
                sentiment_score REAL,
                priority_score INTEGER,
                priority_label TEXT,
                priority_reasons TEXT,
                confidence REAL,
                summary TEXT,
                status TEXT NOT NULL DEFAULT 'Submitted',
                official_note TEXT,
                user_id INTEGER,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS status_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                petition_id INTEGER NOT NULL REFERENCES petitions(id),
                status TEXT NOT NULL,
                note TEXT,
                changed_at TEXT NOT NULL
            )
            """
        )


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def create_petition(data: dict) -> dict:
    tracking_id = "PET-" + secrets.token_hex(3).upper()
    now = _now()
    with _connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO petitions (tracking_id, citizen_name, phone, location,
                input_type, raw_text, extracted_text, extraction_status,
                category, department, urgency, sentiment, sentiment_score,
                priority_score, priority_label, priority_reasons, confidence, summary,
                status, user_id, created_at, updated_at)
            VALUES (:tracking_id, :citizen_name, :phone, :location, :input_type,
                :raw_text, :extracted_text, :extraction_status, :category,
                :department, :urgency, :sentiment, :confidence, :summary,
                'Submitted', :user_id, :now, :now)
            """,
            {**data, "tracking_id": tracking_id, "now": now},
        )
        conn.execute(
            "INSERT INTO status_history (petition_id, status, note, changed_at) VALUES (?, 'Submitted', 'Petition received', ?)",
            (cur.lastrowid, now),
        )
    return get_petition(tracking_id)


def get_petition(tracking_id: str) -> dict | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM petitions WHERE tracking_id = ?", (tracking_id,)
        ).fetchone()
        if row is None:
            return None
        petition = dict(row)
        history = conn.execute(
            "SELECT status, note, changed_at FROM status_history WHERE petition_id = ? ORDER BY id",
            (petition["id"],),
        ).fetchall()
        petition["history"] = [dict(h) for h in history]
        return petition


def list_petitions(department: str | None = None, status: str | None = None) -> list[dict]:
    query, params = "SELECT * FROM petitions WHERE 1=1", []
    if department:
        query += " AND department = ?"
        params.append(department)
    if status:
        query += " AND status = ?"
        params.append(status)
    # Highest ML priority score first, then newest
    query += " ORDER BY priority_score DESC, id DESC"
    with _connect() as conn:
        return [dict(r) for r in conn.execute(query, params).fetchall()]


def update_status(tracking_id: str, status: str, note: str | None) -> dict | None:
    if status not in STATUSES:
        raise ValueError(f"status must be one of {STATUSES}")
    petition = get_petition(tracking_id)
    if petition is None:
        return None
    now = _now()
    with _connect() as conn:
        conn.execute(
            "UPDATE petitions SET status = ?, official_note = ?, updated_at = ? WHERE tracking_id = ?",
            (status, note, now, tracking_id),
        )
        conn.execute(
            "INSERT INTO status_history (petition_id, status, note, changed_at) VALUES (?, ?, ?, ?)",
            (petition["id"], status, note, now),
        )
    return get_petition(tracking_id)


def stats() -> dict:
    with _connect() as conn:
        total = conn.execute("SELECT COUNT(*) c FROM petitions").fetchone()["c"]
        by_status = {r["status"]: r["c"] for r in conn.execute(
            "SELECT status, COUNT(*) c FROM petitions GROUP BY status")}
        by_category = {r["category"]: r["c"] for r in conn.execute(
            "SELECT category, COUNT(*) c FROM petitions GROUP BY category ORDER BY c DESC")}
        by_department = {r["department"]: r["c"] for r in conn.execute(
            "SELECT department, COUNT(*) c FROM petitions GROUP BY department ORDER BY c DESC")}
    return {"total": total, "by_status": by_status,
            "by_category": by_category, "by_department": by_department}


def list_user_petitions(user_id: int) -> list[dict]:
    """Citizen: all petitions submitted from this account, newest first."""
    with _connect() as conn:
        return [dict(r) for r in conn.execute(
            "SELECT * FROM petitions WHERE user_id = ? ORDER BY id DESC",
            (user_id,)).fetchall()]
