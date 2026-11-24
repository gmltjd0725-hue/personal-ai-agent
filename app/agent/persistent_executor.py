from contextlib import closing
import sqlite3
from pathlib import Path
from datetime import datetime, timezone

from app.agent.plan_integrity import (
    plan_fingerprint,
    verify_approved_plan,
)
from app.agent.multi_step_executor import execute_multi_step


DEFAULT_DB = (
    Path(__file__).resolve().parents[2]
    / "data" / "approval_ledger.db"
)


def now_utc():
    return datetime.now(timezone.utc).isoformat()


def connect_db(db_path):
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(
        str(path),
        timeout=10,
    )
    connection.execute("PRAGMA busy_timeout = 10000")

    connection.execute("""
        CREATE TABLE IF NOT EXISTS approvals (
            plan_hash TEXT PRIMARY KEY,
            state TEXT NOT NULL,
            created_at TEXT NOT NULL,
            finished_at TEXT,
            error TEXT
        )
    """)
    connection.commit()
    return connection


def claim_approval(db_path, plan, record):
    if not verify_approved_plan(plan, record):
        raise PermissionError(
            "Invalid approval or modified plan"
        )

    fingerprint = plan_fingerprint(plan)

    with closing(connect_db(db_path)) as connection:
        try:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                """
                INSERT INTO approvals
                    (plan_hash, state, created_at)
                VALUES (?, ?, ?)
                """,
                (fingerprint, "claimed", now_utc()),
            )
            connection.commit()

        except sqlite3.IntegrityError:
            connection.rollback()
            raise PermissionError(
                "Approval already used"
            )

    return fingerprint


def finish_approval(db_path, fingerprint, state, error=None):
    if state not in {"succeeded", "failed"}:
        raise ValueError("Invalid completion state")

    with closing(connect_db(db_path)) as connection:
        connection.execute(
            """
            UPDATE approvals
            SET state = ?, finished_at = ?, error = ?
            WHERE plan_hash = ?
            """,
            (state, now_utc(), error, fingerprint),
        )
        connection.commit()


def get_approval_state(db_path, fingerprint):
    with closing(connect_db(db_path)) as connection:
        row = connection.execute(
            """
            SELECT state FROM approvals
            WHERE plan_hash = ?
            """,
            (fingerprint,),
        ).fetchone()

    return row[0] if row else None


def execute_persistent_plan(
    plan,
    record,
    db_path=None,
):
    db = Path(db_path) if db_path is not None else DEFAULT_DB

    # Atomic database claim happens before any file operations.
    fingerprint = claim_approval(db, plan, record)

    try:
        result = execute_multi_step(plan, record)

    except Exception as exc:
        finish_approval(
            db, fingerprint, "failed",
            type(exc).__name__,
        )
        raise

    state = (
        "succeeded"
        if result.get("status") == "success"
        else "failed"
    )

    finish_approval(
        db,
        fingerprint,
        state,
        result.get("error"),
    )

    return result

