import re

from app.agent.safe_planner import create_validated_plan
from app.agent.task_plan import PlanStatus
from app.agent.approved_workflow import (
    build_read_plan,
    run_approved_request,
)


async def run_ai_approved_request(user_message: str) -> dict:
    if not isinstance(user_message, str) or not user_message.strip():
        return {
            "status": "needs_clarification",
            "message": "Please provide a task request.",
        }

    # Deterministic allowlist: do not run arbitrary model output.
    supported = re.fullmatch(
        r"(?:Read test\.txt|test\.txt(?: 파일)? 읽어줘)",
        user_message.strip(),
        flags=re.IGNORECASE,
    )

    if not supported:
        return {
            "status": "needs_clarification",
            "message": "Only reading test.txt is currently supported.",
        }

    # Ask the local AI to generate a task plan.
    try:
        ai_plan = await create_validated_plan(user_message)
    except Exception as exc:
        return {
            "status": "planner_failed",
            "message": f"{type(exc).__name__}: {exc}",
        }

    if (
        ai_plan.status != PlanStatus.AWAITING_APPROVAL
        or not ai_plan.steps
    ):
        return {
            "status": "needs_clarification",
            "message": (
                ai_plan.clarification_question
                or "The AI plan was incomplete."
            ),
        }

    # AI output is advisory only. Never execute its free-text steps.
    # Construct an independently constrained, approved operation.
    trusted_plan = build_read_plan(user_message)

    if (
        trusted_plan.status != PlanStatus.AWAITING_APPROVAL
        or len(trusted_plan.steps) != 1
    ):
        return {
            "status": "rejected",
            "message": "Operation is not supported.",
        }

    return run_approved_request(user_message)
