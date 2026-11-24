import re

from app.agent.task_plan import TaskPlan, TaskStep, PlanStatus
from app.agent.plan_validator import validate_task_plan
from app.agent.human_approval import request_human_approval
from app.agent.tool_dispatcher import dispatch_approved_tool


def build_read_plan(user_message: str) -> TaskPlan:
    message = user_message.strip()

    # Strictly support one specific read-only command format.
    match = re.fullmatch(
        r"(?:Read test\.txt|test\.txt(?: 파일)? 읽어줘)",
        message,
        flags=re.IGNORECASE,
    )

    if not match:
        return TaskPlan(
            user_request=user_message,
            objective="Clarify requested operation",
            steps=[],
            status=PlanStatus.NEEDS_CLARIFICATION,
            clarification_question=(
                "Currently supported: test.txt 파일 읽어줘. "
                "Other operations are not enabled yet."
            ),
        )

    return TaskPlan(
        user_request=user_message,
        objective="Read test.txt from the workspace",
        steps=[
            TaskStep(
                step_id=1,
                description="Read workspace file: test.txt",
                tool_name="read_workspace_file",
                requires_approval=True,
            )
        ],
        status=PlanStatus.AWAITING_APPROVAL,
    )


def run_approved_request(user_message: str) -> dict:
    plan = build_read_plan(user_message)

    if plan.status == PlanStatus.NEEDS_CLARIFICATION:
        return {
            "status": "needs_clarification",
            "message": plan.clarification_question,
        }

    validation = validate_task_plan(plan)

    if not validation.valid:
        return {
            "status": "rejected",
            "message": "; ".join(validation.errors),
        }

    # Human confirmation is required.
    record = request_human_approval(plan)

    if record is None:
        return {
            "status": "denied",
            "message": "User approval was not provided",
        }

    try:
        result = dispatch_approved_tool(
            plan=plan,
            record=record,
            tool_name="read_workspace_file",
            arguments={"filename": "test.txt"},
        )
    except Exception as exc:
        return {
            "status": "failed",
            "message": f"{type(exc).__name__}: {exc}",
        }

    return {
        "status": "success",
        "tool": result.tool_name,
        "output": result.output,
    }
