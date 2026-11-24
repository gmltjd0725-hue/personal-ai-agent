import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from app.main import app
from app.agent_cli import run_request
from app.api.agent_batch import _pending


KEY = "STEP23_TEST_KEY_123456789012345678901234"
passed = 0
total = 7


def check(name, condition):
    global passed

    if condition:
        passed += 1
        print("PASS:", name)
    else:
        print("FAIL:", name)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        workspace = root / "workspace"
        workspace.mkdir()

        files = {
            "notes.md": "NOTES CONTENT",
            "report.txt": "REPORT CONTENT",
            "third.txt": "THIRD CONTENT",
        }

        for name, value in files.items():
            (workspace / name).write_text(
                value, encoding="utf-8"
            )

        db = root / "approval.db"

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
            client = TestClient(app)
            two_files = (
                "notes.md, report.txt 파일 순서대로 읽어줘"
            )

            # 1. Actual approved execution
            result = run_request(
                two_files, client, KEY, lambda task: True
            )

            check(
                "CLI executes approved two-step request",
                result.get("status") == "success"
                and [
                    item["content"]
                    for item in result.get("results", [])
                ] == ["NOTES CONTENT", "REPORT CONTENT"],
            )

            # 2. User rejection
            result = run_request(
                two_files, client, KEY, lambda task: False
            )

            check(
                "User rejection blocks execution",
                result.get("status") == "denied",
            )

            # 3. Unsupported request
            result = run_request(
                "파일 전부 삭제해줘",
                client, KEY, lambda task: True,
            )

            check(
                "Unsupported command rejected",
                result.get("status") == "rejected",
            )

            # 4. Unsafe path rejected
            result = run_request(
                "../secret.txt, notes.md 파일 순서대로 읽어줘",
                client, KEY, lambda task: True,
            )

            check(
                "Path traversal blocked",
                result.get("status") == "rejected",
            )

            # 5. Three-step execution
            result = run_request(
                "notes.md, report.txt, third.txt "
                "파일 순서대로 읽어줘",
                client, KEY, lambda task: True,
            )

            check(
                "CLI executes approved three-step request",
                result.get("status") == "success"
                and result.get("completed_steps") == 3,
            )

            # 6. SQLite result persisted
            with closing(sqlite3.connect(db)) as conn:
                rows = conn.execute(
                    "SELECT state FROM approvals"
                ).fetchall()

            check(
                "Execution history persisted",
                len(rows) >= 2
                and all(row[0] == "succeeded" for row in rows),
            )

            # 7. Read-only behavior
            check(
                "Source files remain unchanged",
                all(
                    (workspace / name).read_text(
                        encoding="utf-8"
                    ) == value
                    for name, value in files.items()
                ),
            )

            _pending.clear()

    print(f"\nRESULT: {passed}/{total}")

    if passed != total:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
