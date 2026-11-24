import re
from pathlib import Path

from app.agent.safe_planner import create_validated_plan
from app.agent.task_plan import TaskPlan, TaskStep, PlanStatus
from app.agent.plan_validator import validate_task_plan
from app.agent.human_approval import request_human_approval
from app.agent.tool_dispatcher import dispatch_approved_tool
from app.agent import guarded_executor


ALLOWED_EXTENSIONS = {".txt", ".md"}
MAX_SIZE = 1024 * 1024


def extract_filename(message: str) -> str | None:
    if not isinstance(message, str):
        return None

    message = message.strip()

    patterns = [
        r'(?:"([^"]+)"|([^\s"]+))\s*(?:파일\s*)?읽어줘',
        r'Read\s+(?:"([^"]+)"|([^\s"]+))',
    ]

    for pattern in patterns:
        match = re.fullmatch(
            pattern, message, flags=re.IGNORECASE
        )
        if match:
            return next(
                (item for item in match.groups() if item),
                None
            )

    return None


def validate_workspace_file(filename: str) -> Path:
    if (
        not filename
        or filename.startswith(".")
        or filename in {".", ".."}
        or "/" in filename
        or "\\" in filename
        or ":" in filename
        or "\x00" in filename
        or Path(filename).name != filename
    ):
        raise PermissionError("Invalid filename")

    if Path(filename).suffix.lower() not in ALLOWED_EXTENSIONS:
        raise PermissionError("File extension not allowed")

    workspace = guarded_executor.WORKSPACE.resolve()
    target = workspace / filename

    if target.is_symlink():
        raise PermissionError("Symbolic links are not allowed")

    resolved = target.resolve()

    if resolved.parent != workspace:
        raise PermissionError("File is outside the workspace")

    if not resolved.is_file():
        raise FileNotFoundError(filename)

    if resolved.stat().st_size > MAX_SIZE:
        raise ValueError("File exceeds 1 MiB limit")

    return resolved


def build_file_plan(
    user_message: str,
    filename: str,
) -> TaskPlan:
    return TaskPlan(
        user_request=user_message,
        objective=f"Read workspace file: {filename}",
        steps=[
            TaskStep(
                step_id=1,
                description=f"Read workspace file: {filename}",
                tool_name="read_workspace_file",
                requires_approval=True,
            )
        ],
        status=PlanStatus.AWAITING_APPROVAL,
    )


async def run_ai_file_request(user_message: str) -> dict:
    filename = extract_filename(user_message)

    if filename is None:
        return {
            "status": "needs_clarification",
            "message": "Specify a filename, e.g. notes.md 파일 읽어줘",
        }

    try:
        validate_workspace_file(filename)
    except (PermissionError, ValueError, FileNotFoundError) as exc:
        return {
            "status": "rejected",
            "message": str(exc),
        }

    # The AI provides planning advice, not executable arguments.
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
                or "AI plan is incomplete"
            ),
        }

    # Build a trusted plan from the original user request.
    # Do not execute model-generated tool arguments.
    plan = build_file_plan(user_message, filename)
    validation = validate_task_plan(plan)

    if not validation.valid:
        return {
            "status": "rejected",
            "message": "; ".join(validation.errors),
        }

    record = request_human_approval(plan)

    if record is None:
        return {
            "status": "denied",
            "message": "User did not approve",
        }

    # Recheck the file after approval.
    try:
        validate_workspace_file(filename)

        result = dispatch_approved_tool(
            plan=plan,
            record=record,
            tool_name="read_workspace_file",
            arguments={"filename": filename},
        )

        return {
            "status": "success",
            "filename": filename,
            "output": result.output,
        }

    except Exception as exc:
        return {
            "status": "failed",
            "message": f"{type(exc).__name__}: {exc}",
        }
