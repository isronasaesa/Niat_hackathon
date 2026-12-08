"""SQLite database setup, helpers, and default demo account seeding."""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator

import bcrypt

from .config import settings


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(settings.DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def db_session() -> Iterator[sqlite3.Connection]:
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with db_session() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'engineer',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS workspaces (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                name TEXT NOT NULL,
                source_type TEXT NOT NULL,
                repo_url TEXT,
                branch TEXT,
                files_json TEXT NOT NULL,
                custom_rules TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS agent_runs (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                workspace_id TEXT NOT NULL,
                goal TEXT NOT NULL,
                focus TEXT NOT NULL,
                status TEXT NOT NULL,
                plan_json TEXT NOT NULL DEFAULT '[]',
                trace_json TEXT NOT NULL DEFAULT '[]',
                findings_json TEXT NOT NULL DEFAULT '[]',
                summary TEXT DEFAULT '',
                clarification_question TEXT,
                history_json TEXT NOT NULL DEFAULT '[]',
                error_message TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS pending_actions (
                id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                workspace_id TEXT NOT NULL,
                action_type TEXT NOT NULL,
                target_path TEXT NOT NULL,
                title TEXT NOT NULL,
                rationale TEXT NOT NULL,
                content TEXT NOT NULL,
                evidence_json TEXT NOT NULL DEFAULT '[]',
                status TEXT NOT NULL DEFAULT 'pending',
                decision_comment TEXT DEFAULT '',
                execution_result TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                decided_at TEXT,
                FOREIGN KEY (run_id) REFERENCES agent_runs(id) ON DELETE CASCADE,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS finding_feedback (
                id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                workspace_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                finding_id TEXT NOT NULL,
                finding_title TEXT NOT NULL DEFAULT '',
                reason TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(run_id, finding_id),
                FOREIGN KEY (run_id) REFERENCES agent_runs(id) ON DELETE CASCADE,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS audit_logs (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                run_id TEXT,
                event_type TEXT NOT NULL,
                details_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );
            """
        )

        # Ensure custom_rules column exists on pre-existing workspaces tables
        ws_cols = {row["name"] for row in conn.execute("PRAGMA table_info(workspaces)").fetchall()}
        if "custom_rules" not in ws_cols:
            conn.execute("ALTER TABLE workspaces ADD COLUMN custom_rules TEXT NOT NULL DEFAULT ''")

        # Seed demo user so judges can sign in with 1 click
        demo_email = "demo@codeguard.dev"
        existing = conn.execute(
            "SELECT id FROM users WHERE email = ?", (demo_email,)
        ).fetchone()
        if not existing:
            pw_hash = bcrypt.hashpw(b"DemoGuard123!", bcrypt.gensalt()).decode("utf-8")
            conn.execute(
                """
                INSERT INTO users (id, name, email, password_hash, role, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (str(uuid.uuid4()), "Demo Engineer", demo_email, pw_hash, "engineer", utc_now()),
            )

        # Clean up any runs interrupted by an earlier server stop or timeout
        conn.execute(
            """
            UPDATE agent_runs
            SET status = 'failed',
                error_message = COALESCE(error_message, 'Run interrupted before completion.'),
                updated_at = ?
            WHERE status = 'running'
            """,
            (utc_now(),),
        )


def log_audit(
    conn: sqlite3.Connection,
    user_id: str,
    event_type: str,
    details: dict[str, Any],
    run_id: str | None = None,
) -> None:
    conn.execute(
        """
        INSERT INTO audit_logs (id, user_id, run_id, event_type, details_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (str(uuid.uuid4()), user_id, run_id, event_type, json.dumps(details), utc_now()),
    )
