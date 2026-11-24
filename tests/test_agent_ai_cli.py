import asyncio
import os
import tempfile

from pathlib import Path
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient

from app.main import app
from app.agent.task_plan import (
    TaskPlan,
    TaskStep,
    PlanStatus,
)
from app.agent_ai_cli import run_ai_request
from app.api.agent_batch import _pending


KEY = "STEP24_LOCAL_TEST_KEY_123456789012345678901234"

passed = 0
total = 8


def check(name, condition):
    global passed

    if condition:
        passed += 1
        print("PASS:", name)
    else:
        print("FAIL:", name)


def fake_plan(status=PlanStatus.AWAITING_APPROVAL):
    return TaskPlan(
        user_request=(
            "notes.md, report.txt 파일 순서대로 읽어줘"
        ),
        objective="Read two files",
        steps=[
            TaskStep(
                step_id=1,
                description="Read two files",
                requires_approval=True,
            )
        ],
        status=status,
    )


async def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        workspace = root / "workspace"
        workspace.mkdir()

        (workspace / "notes.md").write_text(
            "NOTES", encoding="utf-8"
        )
        (workspace / "report.txt").write_text(
            "REPORT", encoding="utf-8"
        )

        db = root / "step24.db"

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
            request = (
                "notes.md, report.txt 파일 순서대로 읽어줘"
            )

            # 1. Unsafe request never reaches AI.
            with patch(
                "app.agent_ai_cli.create_validated_plan",
                new_callable=AsyncMock,
            ) as planner:
                result = await run_ai_request(
                    "모든 파일 삭제해줘",
                    client, KEY, lambda task: True,
                )

                check(
                    "Unsafe request blocked before AI",
                    result["status"] == "rejected"
                    and planner.await_count == 0,
                )

            # 2. Invalid path
            result = await run_ai_request(
                "../secret.txt, notes.md 파일 순서대로 읽어줘",
                client, KEY, lambda task: True,
            )
            check(
                "Path traversal blocked",
                result["status"] == "rejected",
            )

            # 3. Model unavailable
            with patch(
                "app.agent_ai_cli.create_validated_plan",
                new_callable=AsyncMock,
                side_effect=ConnectionError("offline"),
            ):
                result = await run_ai_request(
                    request, client, KEY,
                    lambda task: True,
                )
                check(
                    "Model failure handled",
                    result["status"] == "planner_failed",
                )

            # 4. Incomplete AI plan
            with patch(
                "app.agent_ai_cli.create_validated_plan",
                new_callable=AsyncMock,
                return_value=fake_plan(
                    PlanStatus.NEEDS_CLARIFICATION
                ),
            ):
                result = await run_ai_request(
                    request, client, KEY,
                    lambda task: True,
                )
                check(
                    "Incomplete AI plan blocked",
                    result["status"]
                    == "needs_clarification",
                )

            # 5. User declines
            with patch(
                "app.agent_ai_cli.create_validated_plan",
                new_callable=AsyncMock,
                return_value=fake_plan(),
            ):
                result = await run_ai_request(
                    request, client, KEY,
                    lambda task: False,
                )
                check(
                    "User rejection blocks execution",
                    result["status"] == "denied",
                )

            # 6. User approves actual file reads
            with patch(
                "app.agent_ai_cli.create_validated_plan",
                new_callable=AsyncMock,
                return_value=fake_plan(),
            ):
                result = await run_ai_request(
                    request, client, KEY,
                    lambda task: True,
                )

                check(
                    "AI-to-executor integration succeeds",
                    result["status"] == "success"
                    and [
                        item["content"]
                        for item in result["results"]
                    ] == ["NOTES", "REPORT"],
                )

            # 7. Original filenames preserved
            check(
                "Exact requested files preserved",
                result.get("requested_files")
                == ["notes.md", "report.txt"],
            )

            # 8. Source files unchanged
            check(
                "Files remain unchanged",
                (workspace / "notes.md").read_text(
                    encoding="utf-8"
                ) == "NOTES"
                and (workspace / "report.txt").read_text(
                    encoding="utf-8"
                ) == "REPORT",
            )

            _pending.clear()

    print(f"\nRESULT: {passed}/{total}")

    if passed != total:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
