import re
import threading
import uuid

from app.agent.task_plan import TaskPlan, TaskStep, PlanStatus
from app.agent.plan_validator import validate_task_plan
from app.agent.plan_integrity import (
    plan_fingerprint,
    verify_approved_plan,
)
from app.agent.human_approval import request_human_approval
from app.agent.multi_file_workflow import validate_workspace_file


MAX_STEPS = 3

# In-memory protection against reuse of a completed approval.
# This is process-local, not persistent storage.
_used_plan_hashes = set()
_lock = threading.Lock()


def parse_batch_request(message: str) -> list[str]:
    if not isinstance(message, str):
        raise ValueError("Request must be text")

    match = re.fullmatch(
        r"(.+?)\s*파일\s*순서대로\s*읽어줘[.!]?",
        message.strip(),
    )

    if not match:
        raise ValueError(
            "Expected: notes.md, report.txt 파일 순서대로 읽어줘"
        )

    filenames = [
        part.strip()
        for part in match.group(1).split(",")
    ]

    if not 2 <= len(filenames) <= MAX_STEPS:
        raise ValueError("Only 2 or 3 files are allowed")

    if len(set(filenames)) != len(filenames):
        raise ValueError("Duplicate filenames are not allowed")

    for filename in filenames:
        # Parse-level restriction; actual workspace and
        # file checks happen before execution.
        if not re.fullmatch(
            r"[A-Za-z0-9가-힣_-][A-Za-z0-9가-힣_.-]*\.(?:txt|md)",
            filename,
            flags=re.IGNORECASE,
        ):
            raise ValueError(f"Invalid filename: {filename}")

    return filenames


def create_batch_plan(message: str) -> TaskPlan:
    filenames = parse_batch_request(message)

    steps = [
        TaskStep(
            step_id=index,
            description=f"Read workspace file: {filename}",
            tool_name="read_workspace_file",
            requires_approval=True,
        )
        for index, filename in enumerate(filenames, start=1)
    ]

    return TaskPlan(
        user_request=message,
        objective=(
            "Read files sequentially: "
            + ", ".join(filenames)
            + " | request_id=" + uuid.uuid4().hex
        ),
        steps=steps,
        status=PlanStatus.AWAITING_APPROVAL,
    )


def _validated_filenames(plan: TaskPlan) -> list[str]:
    validation = validate_task_plan(plan)

    if not validation.valid:
        raise PermissionError(
            "; ".join(validation.errors)
        )

    if not 2 <= len(plan.steps) <= MAX_STEPS:
        raise PermissionError("Invalid number of steps")

    requested = parse_batch_request(plan.user_request)

    for index, (step, filename) in enumerate(
        zip(plan.steps, requested), start=1
    ):
        if (
            step.step_id != index
            or step.tool_name != "read_workspace_file"
            or not step.requires_approval
            or step.description
            != f"Read workspace file: {filename}"
        ):
            raise PermissionError("Step does not match request")

    return requested


def read_validated_file(filename: str) -> str:
    # Revalidate immediately before reading.
    target = validate_workspace_file(filename)
    return target.read_text(encoding="utf-8-sig")


def execute_multi_step(plan, record) -> dict:
    if not verify_approved_plan(plan, record):
        raise PermissionError("Invalid or modified approval")

    filenames = _validated_filenames(plan)

    # Preflight check of every file before starting.
    for filename in filenames:
        validate_workspace_file(filename)

    fingerprint = plan_fingerprint(plan)

    with _lock:
        if fingerprint in _used_plan_hashes:
            raise PermissionError("Approval already used")

        # Consume before executing the first operation.
        _used_plan_hashes.add(fingerprint)

    results = []

    for index, filename in enumerate(filenames, start=1):
        try:
            content = read_validated_file(filename)
        except Exception as exc:
            return {
                "status": "failed",
                "completed_steps": len(results),
                "failed_step": index,
                "remaining_steps_skipped": (
                    len(filenames) - index
                ),
                "error": type(exc).__name__,
                # Do not expose partially read file contents.
            }

        results.append({
            "step": index,
            "filename": filename,
            "content": content,
        })

    return {
        "status": "success",
        "completed_steps": len(results),
        "results": results,
    }


def run_batch_plan(plan: TaskPlan) -> dict:
    try:
        _validated_filenames(plan)

        record = request_human_approval(plan)

        if record is None:
            return {
                "status": "denied",
                "completed_steps": 0,
            }

        return execute_multi_step(plan, record)

    except Exception as exc:
        return {
            "status": "rejected",
            "completed_steps": 0,
            "error": type(exc).__name__,
        }
