import asyncio
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

from app.agent.task_plan import TaskPlan, TaskStep, PlanStatus
from app.agent.plan_integrity import plan_fingerprint
from app.agent.multi_file_workflow import (
    extract_filename,
    validate_workspace_file,
    build_file_plan,
    run_ai_file_request,
)


def fake_ai_plan():
    return TaskPlan(
        user_request="notes.md 파일 읽어줘",
        objective="Read workspace file",
        steps=[
            TaskStep(
                step_id=1,
                description="Read file",
                requires_approval=True,
            )
        ],
        status=PlanStatus.AWAITING_APPROVAL,
    )


async def main():
    passed = 0
    total = 9

    def check(label, condition):
        nonlocal passed
        if condition:
            passed += 1
            print("PASS:", label)
        else:
            print("FAIL:", label)

    with tempfile.TemporaryDirectory() as tmp:
        workspace = Path(tmp).resolve()
        (workspace / "notes.md").write_text(
            "NOTES CONTENT", encoding="utf-8"
        )
        (workspace / "report.txt").write_text(
            "REPORT CONTENT", encoding="utf-8"
        )

        with patch(
            "app.agent.guarded_executor.WORKSPACE",
            workspace,
        ):
            # 1. Korean command parsing
            check(
                "Korean filename parsed",
                extract_filename("notes.md 파일 읽어줘")
                == "notes.md",
            )

            # 2. English command parsing
            check(
                "English filename parsed",
                extract_filename("Read report.txt")
                == "report.txt",
            )

            # 3. Unclear command
            result = await run_ai_file_request("파일 읽어줘")
            check(
                "Unclear request blocked",
                result["status"] == "needs_clarification",
            )

            # 4. Path traversal
            result = await run_ai_file_request(
                "../secrets.txt 파일 읽어줘"
            )
            check(
                "Path traversal blocked",
                result["status"] == "rejected",
            )

            # 5. Disallowed file type
            result = await run_ai_file_request(
                "program.exe 파일 읽어줘"
            )
            check(
                "Disallowed extension blocked",
                result["status"] == "rejected",
            )

            # 6. Missing file
            result = await run_ai_file_request(
                "missing.txt 파일 읽어줘"
            )
            check(
                "Missing file rejected",
                result["status"] == "rejected",
            )

            # 7. Planner connection error
            with patch(
                "app.agent.multi_file_workflow.create_validated_plan",
                new_callable=AsyncMock,
                side_effect=ConnectionError("Model offline"),
            ):
                result = await run_ai_file_request(
                    "notes.md 파일 읽어줘"
                )
                check(
                    "Planner failure handled",
                    result["status"] == "planner_failed",
                )

            # 8. User rejects approval
            with patch(
                "app.agent.multi_file_workflow.create_validated_plan",
                new_callable=AsyncMock,
                return_value=fake_ai_plan(),
            ), patch("builtins.input", return_value="NO"):
                result = await run_ai_file_request(
                    "notes.md 파일 읽어줘"
                )
                check(
                    "User rejection blocks execution",
                    result["status"] == "denied",
                )

            # 9. User approves exact file read
            request = "report.txt 파일 읽어줘"
            plan = build_file_plan(request, "report.txt")
            confirmation = (
                "APPROVE " + plan_fingerprint(plan)[:12]
            )

            with patch(
                "app.agent.multi_file_workflow.create_validated_plan",
                new_callable=AsyncMock,
                return_value=fake_ai_plan(),
            ), patch(
                "builtins.input",
                return_value=confirmation,
            ):
                result = await run_ai_file_request(request)
                check(
                    "Approved second file read succeeds",
                    result["status"] == "success"
                    and result["output"] == "REPORT CONTENT",
                )

    print(f"\nRESULT: {passed}/{total} tests passed")

    if passed != total:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
