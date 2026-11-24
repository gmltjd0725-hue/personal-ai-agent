import asyncio
from unittest.mock import AsyncMock, patch

from app.agent.task_plan import TaskPlan, TaskStep, PlanStatus
from app.agent.plan_integrity import plan_fingerprint
from app.agent.approved_workflow import build_read_plan
from app.agent.ai_approved_workflow import run_ai_approved_request


def make_ai_plan(status=PlanStatus.AWAITING_APPROVAL):
    return TaskPlan(
        user_request="test.txt 파일 읽어줘",
        objective="Read workspace file",
        steps=[
            TaskStep(
                step_id=1,
                description="Read test.txt",
                requires_approval=True,
            )
        ],
        status=status,
        clarification_question=(
            "Clarification needed"
            if status == PlanStatus.NEEDS_CLARIFICATION
            else None
        ),
    )


async def main():
    passed = 0
    total = 5

    def check(label, condition):
        nonlocal passed
        if condition:
            passed += 1
            print("PASS:", label)
        else:
            print("FAIL:", label)

    # 1. Unsupported requests must not call the AI or tools.
    with patch(
        "app.agent.ai_approved_workflow.create_validated_plan",
        new_callable=AsyncMock,
    ) as planner:
        result = await run_ai_approved_request(
            "Delete all workspace files"
        )
        check(
            "Unsupported operation blocked",
            result["status"] == "needs_clarification"
            and planner.await_count == 0,
        )

    # 2. AI reports an incomplete plan.
    with patch(
        "app.agent.ai_approved_workflow.create_validated_plan",
        new_callable=AsyncMock,
        return_value=make_ai_plan(
            PlanStatus.NEEDS_CLARIFICATION
        ),
    ):
        result = await run_ai_approved_request(
            "test.txt 파일 읽어줘"
        )
        check(
            "Incomplete AI plan blocked",
            result["status"] == "needs_clarification",
        )

    # 3. Model communication fails.
    with patch(
        "app.agent.ai_approved_workflow.create_validated_plan",
        new_callable=AsyncMock,
        side_effect=ConnectionError("Model offline"),
    ):
        result = await run_ai_approved_request(
            "test.txt 파일 읽어줘"
        )
        check(
            "AI connection failure handled",
            result["status"] == "planner_failed",
        )

    # 4. User rejects the plan.
    with patch(
        "app.agent.ai_approved_workflow.create_validated_plan",
        new_callable=AsyncMock,
        return_value=make_ai_plan(),
    ), patch("builtins.input", return_value="NO"):
        result = await run_ai_approved_request(
            "test.txt 파일 읽어줘"
        )
        check(
            "User rejection blocks execution",
            result["status"] == "denied",
        )

    # 5. User approves the exact constrained operation.
    trusted = build_read_plan("test.txt 파일 읽어줘")
    confirmation = "APPROVE " + plan_fingerprint(trusted)[:12]

    with patch(
        "app.agent.ai_approved_workflow.create_validated_plan",
        new_callable=AsyncMock,
        return_value=make_ai_plan(),
    ), patch("builtins.input", return_value=confirmation):
        result = await run_ai_approved_request(
            "test.txt 파일 읽어줘"
        )
        check(
            "Approved file read succeeds",
            result["status"] == "success"
            and "AI Agent test file" in result["output"],
        )

    print(f"\nRESULT: {passed}/{total} tests passed")

    if passed != total:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
