from dataclasses import dataclass
from typing import Any

from app.agent.task_plan import TaskPlan
from app.agent.plan_integrity import (
    ApprovalRecord,
    verify_approved_plan,
)
from app.agent.guarded_executor import execute_approved_read


@dataclass
class ToolResult:
    success: bool
    tool_name: str
    output: Any = None
    error: str | None = None


def dispatch_approved_tool(
    plan: TaskPlan,
    record: ApprovalRecord,
    tool_name: str,
    arguments: dict,
) -> ToolResult:

    # Reject unapproved or modified plans.
    if not verify_approved_plan(plan, record):
        raise PermissionError("Invalid approval or modified plan")

    # This version supports exactly one approved operation.
    if len(plan.steps) != 1:
        raise PermissionError("Expected one approved step")

    step = plan.steps[0]

    # The requested tool must match the approved tool.
    if step.tool_name != tool_name:
        raise PermissionError("Tool does not match approved plan")

    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a dictionary")

    # Explicit tool allowlist.
    if tool_name == "read_workspace_file":
        if set(arguments) != {"filename"}:
            raise PermissionError("Unexpected tool arguments")

        filename = arguments["filename"]

        if not isinstance(filename, str):
            raise ValueError("Filename must be a string")

        content = execute_approved_read(
            plan,
            record,
            filename,
        )

        return ToolResult(
            success=True,
            tool_name=tool_name,
            output=content,
        )

    # All other tools are disabled.
    raise PermissionError(
        f"Tool is not permitted: {tool_name}"
    )
