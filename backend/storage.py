"""SQLite-backed personal clean-to-explicit replacement library."""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).resolve().parents[1] / "bleepoff.sqlite3"

def connect() -> sqlite3.Connection:
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute("""
        CREATE TABLE IF NOT EXISTS replacements (
            source_id TEXT PRIMARY KEY,
            source_name TEXT NOT NULL,
            source_artists TEXT NOT NULL,
            replacement_id TEXT NOT NULL,
            replacement_name TEXT NOT NULL,
            replacement_artists TEXT NOT NULL,
            replacement_url TEXT NOT NULL,
            match_score REAL NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    return db

def save_replacement(source: dict[str, Any], replacement: dict[str, Any]) -> None:
    with connect() as db:
        db.execute("""
            INSERT INTO replacements (
                source_id, source_name, source_artists, replacement_id,
                replacement_name, replacement_artists, replacement_url, match_score,
                updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(source_id) DO UPDATE SET
                source_name=excluded.source_name,
                source_artists=excluded.source_artists,
                replacement_id=excluded.replacement_id,
                replacement_name=excluded.replacement_name,
                replacement_artists=excluded.replacement_artists,
                replacement_url=excluded.replacement_url,
                match_score=excluded.match_score,
                updated_at=CURRENT_TIMESTAMP
        """, (
            source["id"], source["name"], source["artists"],
            replacement["id"], replacement["name"], replacement["artists"],
            replacement["url"], float(replacement.get("score", 0))
        ))

def list_replacements() -> list[dict[str, Any]]:
    with connect() as db:
        return [dict(row) for row in db.execute(
            "SELECT * FROM replacements ORDER BY updated_at DESC"
        ).fetchall()]

def delete_replacement(source_id: str) -> bool:
    with connect() as db:
        cursor = db.execute("DELETE FROM replacements WHERE source_id = ?", (source_id,))
        return cursor.rowcount > 0


def find_replacement(source_id: str) -> dict[str, Any] | None:
    """Return the saved replacement for a Spotify source track ID."""
    if not source_id:
        return None
    with connect() as db:
        row = db.execute(
            "SELECT * FROM replacements WHERE source_id = ?",
            (source_id,)
        ).fetchone()
        return dict(row) if row else None
