from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.agent.multi_file_workflow import (
    extract_filename,
    validate_workspace_file,
    build_file_plan,
)
from app.agent.safe_planner import create_validated_plan
from app.agent.task_plan import PlanStatus
from app.agent.plan_validator import validate_task_plan
from app.agent.plan_integrity import plan_fingerprint


router = APIRouter(prefix="/agent", tags=["AI Agent"])


class PreviewRequest(BaseModel):
    message: str = Field(min_length=1, max_length=500)


@router.post("/preview")
async def preview_agent_task(request: PreviewRequest):
    filename = extract_filename(request.message)

    if filename is None:
        return {
            "status": "needs_clarification",
            "message": "Specify a file to read.",
        }

    try:
        validate_workspace_file(filename)
    except (PermissionError, ValueError, FileNotFoundError) as exc:
        return {
            "status": "rejected",
            "message": str(exc),
        }

    try:
        ai_plan = await create_validated_plan(request.message)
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
                or "AI did not create a valid plan."
            ),
        }

    # Never execute free-text AI instructions.
    trusted_plan = build_file_plan(
        request.message,
        filename,
    )

    validation = validate_task_plan(trusted_plan)

    if not validation.valid:
        return {
            "status": "rejected",
            "message": "; ".join(validation.errors),
        }

    return {
        "status": "awaiting_manual_approval",
        "filename": filename,
        "objective": trusted_plan.objective,
        "steps": [
            step.description for step in trusted_plan.steps
        ],
        "plan_hash": plan_fingerprint(trusted_plan),
        "approval_required": True,
        "executed": False,
        "message": (
            "Preview only. Actual execution requires "
            "the separate interactive CLI approval workflow."
        ),
    }
