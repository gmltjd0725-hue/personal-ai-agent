from contextlib import closing
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from app.main import app
from app.api.agent_batch import _pending


KEY = "LOCAL_TEST_APPROVAL_KEY_12345678901234567890"
client = TestClient(app)
passed = 0
total = 10


def check(label, condition):
    global passed
    if condition:
        passed += 1
        print("PASS:", label)
    else:
        print("FAIL:", label)


def prepare(message, key=KEY):
    return client.post(
        "/agent/batch/prepare",
        headers={"X-Agent-Approval-Key": key},
        json={"message": message},
    )


def execute(task, key=KEY, confirmation=None):
    return client.post(
        "/agent/batch/approve-execute",
        headers={"X-Agent-Approval-Key": key},
        json={
            "task_id": task["task_id"],
            "confirmation": (
                confirmation
                if confirmation is not None
                else task["confirmation"]
            ),
        },
    )


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        workspace = root / "workspace"
        workspace.mkdir()

        (workspace / "notes.md").write_text(
            "NOTES CONTENT", encoding="utf-8"
        )
        (workspace / "report.txt").write_text(
            "REPORT CONTENT", encoding="utf-8"
        )
        (workspace / "third.txt").write_text(
            "THIRD CONTENT", encoding="utf-8"
        )

        db = root / "approval_ledger.db"

        with patch(
            "app.agent.guarded_executor.WORKSPACE",
            workspace.resolve(),
        ), patch.dict(
            os.environ,
            {
                "AGENT_APPROVAL_KEY": KEY,
                "AGENT_APPROVAL_DB": str(db),
            },
        ):
            # 1. Actual endpoint availability
            response = client.post(
                "/agent/batch/prepare",
                json={},
            )
            check(
                "Batch API registered",
                response.status_code == 422,
            )

            # 2. Missing key
            response = client.post(
                "/agent/batch/prepare",
                json={
                    "message":
                    "notes.md, report.txt 파일 순서대로 읽어줘"
                },
            )
            check(
                "Unauthenticated prepare blocked",
                response.status_code == 403,
            )

            # 3. Path traversal
            response = prepare(
                "../secret.txt, notes.md 파일 순서대로 읽어줘"
            )
            check(
                "Path traversal blocked",
                response.json().get("status") == "rejected",
            )

            # 4. Unsupported operation
            response = prepare("모든 파일 삭제해줘")
            check(
                "Unsupported operation blocked",
                response.json().get("status") == "rejected",
            )

            # 5. Prepare only
            response = prepare(
                "notes.md, report.txt 파일 순서대로 읽어줘"
            )
            task = response.json()

            check(
                "Plan prepared without execution",
                response.status_code == 200
                and task.get("status") == "awaiting_approval"
                and task.get("executed") is False
                and "NOTES CONTENT" not in str(task),
            )

            # 6. Wrong key
            response = execute(task, key="wrong")
            check(
                "Invalid execution key blocked",
                response.status_code == 403,
            )

            # 7. Wrong approval phrase
            response = execute(task, confirmation="NO")
            check(
                "Wrong confirmation blocked",
                response.status_code == 403,
            )

            # 8. Execute two steps
            response = execute(task)
            result = response.json()
            check(
                "Approved two-step execution",
                response.status_code == 200
                and result.get("status") == "success"
                and [
                    item["content"]
                    for item in result.get("results", [])
                ] == ["NOTES CONTENT", "REPORT CONTENT"],
            )

            # 9. Replay denied
            response = execute(task)
            check(
                "One-time approval replay blocked",
                response.status_code == 404,
            )

            # 10. SQLite approval state recorded
            import sqlite3
            with closing(sqlite3.connect(db)) as connection:
                row = connection.execute(
                    "SELECT state FROM approvals"
                ).fetchone()

            check(
                "Persistent execution state recorded",
                row is not None and row[0] == "succeeded",
            )

            _pending.clear()

    print(f"\nRESULT: {passed}/{total}")

    if passed != total:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

