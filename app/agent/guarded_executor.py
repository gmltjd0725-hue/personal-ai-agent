from pathlib import Path

from app.agent.task_plan import TaskPlan
from app.agent.plan_integrity import (
    ApprovalRecord,
    verify_approved_plan,
)


WORKSPACE = (
    Path(__file__).resolve().parents[2] / "data" / "workspace"
).resolve()


def execute_approved_read(
    plan: TaskPlan,
    record: ApprovalRecord,
    filename: str,
) -> str:
    # 1. Verify the approved plan.
    if not verify_approved_plan(plan, record):
        raise PermissionError("Unapproved or modified plan")

    # 2. Restrict execution to one approved step.
    if len(plan.steps) != 1:
        raise PermissionError("Expected exactly one approved step")

    step = plan.steps[0]

    if (
        step.tool_name != "read_workspace_file"
        or not step.requires_approval
        or step.description != f"Read workspace file: {filename}"
    ):
        raise PermissionError("Operation does not match approval")

    # 3. Restrict filename and path.
    if (
        not filename
        or Path(filename).name != filename
        or filename in (".", "..")
        or "/" in filename
        or "\\" in filename
        or ":" in filename
    ):
        raise PermissionError("Invalid filename")

    if not WORKSPACE.is_dir():
        raise FileNotFoundError("Workspace does not exist")

    target = WORKSPACE / filename

    if target.is_symlink():
        raise PermissionError("Symlinks are not allowed")

    resolved = target.resolve()

    if resolved.parent != WORKSPACE:
        raise PermissionError("Path outside workspace")

    if not resolved.is_file():
        raise FileNotFoundError(filename)

    if resolved.stat().st_size > 1024 * 1024:
        raise ValueError("File exceeds 1 MiB limit")

    # 4. Execute the approved read-only operation.
    return resolved.read_text(encoding="utf-8-sig")
