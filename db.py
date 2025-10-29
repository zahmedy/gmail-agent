# db.py
from __future__ import annotations
import json, sqlite3, pathlib, time
from typing import Any, Dict, List, Optional, Tuple

DB_PATH = pathlib.Path("email_summaries.db")

DDL = """
CREATE TABLE IF NOT EXISTS summaries (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  gmail_id TEXT,                -- message id (nullable for now if you don't pass it)
  subject TEXT,
  sender TEXT,
  mode TEXT CHECK(mode IN ('json','text')),
  summary_json TEXT,            -- JSON for mode='json' or wrapped text for mode='text'
  created_at INTEGER            -- unix epoch seconds
);
CREATE INDEX IF NOT EXISTS idx_summaries_created ON summaries(created_at DESC);
CREATE UNIQUE INDEX IF NOT EXISTS uniq_summaries_gmail
    ON summaries(gmail_id)
    WHERE gmail_id IS NOT NULL;
"""

def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn

def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(DDL)

def save_summary(
    *,
    gmail_id: str,
    subject: str,
    sender: str,
    mode: str,
    summary: Any
) -> int:
    """Persist one summary. `summary` can be dict or str."""
    payload = summary if isinstance(summary, str) else json.dumps(summary, ensure_ascii=False)
    ts = int(time.time())
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO summaries (gmail_id, subject, sender, mode, summary_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (gmail_id, subject, sender, mode, payload, ts),
        )
        return cur.lastrowid

def fetch_recent_summaries(limit: int = 10, offset: int = 0):
    """
    Return rows newest-first. Each row: dict with id, gmail_id, subject, sender, mode, summary_json, created_at.
    """
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.execute(
            "SELECT id, gmail_id, subject, sender, mode, summary_json, created_at "
            "FROM summaries ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (int(limit), int(offset)),
        )
        return [dict(row) for row in cur.fetchall()]

def get_summary_by_gmail_id(gmail_id: str):
    if not gmail_id:
        return None
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.execute(
            """
            SELECT id, gmail_id, subject, sender, mode, summary_json, created_at
            FROM summaries WHERE gmail_id = ? LIMIT 1
            """,
            (gmail_id,),
        )
        row = cur.fetchone()
        return dict(row) if row else None