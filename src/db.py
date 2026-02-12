"""
SQLite storage for evaluation results.

Used by the API server for persistent storage. The CLI filesystem
storage in results.py continues to work independently.
"""

import json
import os
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from .types import EvaluationReport
from .results import report_to_dict

_DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "evaluations.db"
DATABASE_PATH = Path(os.getenv("DATABASE_PATH", str(_DEFAULT_DB_PATH)))


def _get_connection() -> sqlite3.Connection:
    """Get a SQLite connection with row_factory set."""
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DATABASE_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create the evaluations table if it doesn't exist."""
    conn = _get_connection()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS evaluations (
                id TEXT PRIMARY KEY,
                persona_name TEXT NOT NULL,
                objectives TEXT NOT NULL,
                avg_score REAL,
                total_turns INTEGER,
                stopped_reason TEXT,
                report TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        conn.commit()
    finally:
        conn.close()


def save_evaluation(report: EvaluationReport) -> str:
    """Save an evaluation report to SQLite. Returns the new evaluation ID."""
    eval_id = str(uuid.uuid4())
    report_dict = report_to_dict(report)

    persona_name = report.persona_used.split("—")[0].strip()
    objectives = json.dumps([obj.value for obj in report.objectives_tested])
    avg_score = 0.0
    if report.scores:
        avg_score = round(sum(s.score for s in report.scores) / len(report.scores), 1)

    conn = _get_connection()
    try:
        conn.execute(
            """INSERT INTO evaluations
               (id, persona_name, objectives, avg_score, total_turns,
                stopped_reason, report, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                eval_id,
                persona_name,
                objectives,
                avg_score,
                report.total_turns,
                report.stopped_reason,
                json.dumps(report_dict, ensure_ascii=False),
                datetime.now().isoformat(),
            ),
        )
        conn.commit()
    finally:
        conn.close()

    return eval_id


def get_evaluation(eval_id: str) -> Optional[dict]:
    """Get a single evaluation by ID. Returns None if not found."""
    conn = _get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM evaluations WHERE id = ?", (eval_id,)
        ).fetchone()
        if row is None:
            return None
        return {
            "id": row["id"],
            "persona_name": row["persona_name"],
            "objectives": json.loads(row["objectives"]),
            "avg_score": row["avg_score"],
            "total_turns": row["total_turns"],
            "stopped_reason": row["stopped_reason"],
            "report": json.loads(row["report"]),
            "created_at": row["created_at"],
        }
    finally:
        conn.close()


def list_evaluations() -> list[dict]:
    """List all evaluations, newest first. Returns summaries (no full report)."""
    conn = _get_connection()
    try:
        rows = conn.execute(
            """SELECT id, persona_name, objectives, avg_score, total_turns,
                      stopped_reason, created_at
               FROM evaluations ORDER BY created_at DESC"""
        ).fetchall()
        return [
            {
                "id": row["id"],
                "persona_name": row["persona_name"],
                "objectives": json.loads(row["objectives"]),
                "avg_score": row["avg_score"],
                "total_turns": row["total_turns"],
                "stopped_reason": row["stopped_reason"],
                "created_at": row["created_at"],
            }
            for row in rows
        ]
    finally:
        conn.close()
