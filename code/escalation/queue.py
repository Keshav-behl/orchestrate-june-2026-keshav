"""
SQLite-backed escalation queue for human review cases.
"""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Optional


DB_PATH = Path(".cache/escalation.db")


class EscalationQueue:
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._conn() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS escalations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    claim_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    reasons TEXT NOT NULL,
                    image_sha256s TEXT,
                    flags TEXT,
                    claim_parse TEXT,
                    vision_response TEXT,
                    output_row TEXT,
                    human_decision TEXT,
                    reviewer_notes TEXT,
                    created_at REAL NOT NULL,
                    resolved_at REAL
                )
            """)
            conn.commit()

    async def enqueue(
        self,
        claim_id: str,
        user_id: str,
        reasons: list[str],
        image_sha256s: list[str] | None = None,
        flags: list[str] | None = None,
        claim_parse: dict | None = None,
        vision_response: dict | None = None,
        output_row: dict | None = None,
    ) -> int:
        with self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO escalations
                    (claim_id, user_id, reasons, image_sha256s, flags,
                     claim_parse, vision_response, output_row, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    claim_id,
                    user_id,
                    json.dumps(reasons),
                    json.dumps(image_sha256s or []),
                    json.dumps(flags or []),
                    json.dumps(claim_parse or {}),
                    json.dumps(vision_response or {}),
                    json.dumps(output_row or {}),
                    time.time(),
                ),
            )
            conn.commit()
            return cur.lastrowid

    def get_queue(self, limit: int = 50, include_resolved: bool = False) -> list[dict]:
        with self._conn() as conn:
            if include_resolved:
                rows = conn.execute(
                    "SELECT * FROM escalations ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM escalations WHERE human_decision IS NULL "
                    "ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        return [dict(r) for r in rows]

    def resolve(
        self,
        claim_id: str,
        decision: str,
        reviewer_notes: str = "",
    ) -> bool:
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE escalations SET human_decision=?, reviewer_notes=?, resolved_at=? "
                "WHERE claim_id=? AND human_decision IS NULL",
                (decision, reviewer_notes, time.time(), claim_id),
            )
            conn.commit()
            return cur.rowcount > 0

    def stats(self) -> dict:
        with self._conn() as conn:
            total = conn.execute("SELECT COUNT(*) FROM escalations").fetchone()[0]
            pending = conn.execute(
                "SELECT COUNT(*) FROM escalations WHERE human_decision IS NULL"
            ).fetchone()[0]
            resolved = total - pending
        return {"total": total, "pending": pending, "resolved": resolved}
