import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[2] / "data" / "agent.db"


def initialize_database():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS task_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_message TEXT NOT NULL,
                agent_response TEXT NOT NULL,
                tool_used TEXT,
                tool_result TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)


def save_task(user_message, agent_response, tool_used=None, tool_result=None):
    initialize_database()

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.execute(
            """
            INSERT INTO task_history
            (user_message, agent_response, tool_used, tool_result)
            VALUES (?, ?, ?, ?)
            """,
            (user_message, agent_response, tool_used, tool_result)
        )
        return cursor.lastrowid


def get_recent_tasks(limit=10):
    initialize_database()

    if not isinstance(limit, int) or not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")

    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT * FROM task_history
            ORDER BY id DESC LIMIT ?
            """,
            (limit,)
        ).fetchall()

    return [dict(row) for row in rows]
