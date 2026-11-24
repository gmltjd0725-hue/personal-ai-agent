import os
import secrets
import threading
import time
from dataclasses import dataclass

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

from app.api.agent_preview import (
    PreviewRequest,
    preview_agent_task,
)
from app.agent.multi_file_workflow import (
    build_file_plan,
    validate_workspace_file,
)
from app.agent.approval_gate import approve_plan
from app.agent.plan_integrity import (
    plan_fingerprint,
    create_approval_record,
)
from app.agent.tool_dispatcher import dispatch_approved_tool


router = APIRouter(prefix="/agent", tags=["AI Agent Execution"])

TTL_SECONDS = 300
_lock = threading.Lock()
_pending = {}


@dataclass
class PendingTask:
    plan: object
    filename: str
    expires_at: float


class ApprovalRequest(BaseModel):
    task_id: str = Field(min_length=1)
    confirmation: str = Field(min_length=1)


def check_approval_key(provided: str | None):
    expected = os.environ.get("AGENT_APPROVAL_KEY", "")

    if len(expected) < 32:
        raise HTTPException(
            status_code=503,
            detail="Approval API is not configured",
        )

    if not provided or not secrets.compare_digest(
        provided, expected
    ):
        raise HTTPException(
            status_code=403,
            detail="Invalid approval credentials",
        )


@router.post("/prepare")
async def prepare_task(request: PreviewRequest):
    # Existing preview performs file validation and AI planning.
    result = await preview_agent_task(request)

    if result.get("status") != "awaiting_manual_approval":
        return result

    filename = result["filename"]
    validate_workspace_file(filename)

    plan = build_file_plan(request.message, filename)
    fingerprint = plan_fingerprint(plan)
    task_id = secrets.token_urlsafe(24)

    with _lock:
        now = time.monotonic()

        for old_id, item in list(_pending.items()):
            if item.expires_at <= now:
                del _pending[old_id]

        _pending[task_id] = PendingTask(
            plan=plan,
            filename=filename,
            expires_at=now + TTL_SECONDS,
        )

    return {
        "status": "awaiting_approval",
        "task_id": task_id,
        "filename": filename,
        "objective": plan.objective,
        "confirmation": "APPROVE " + fingerprint[:12],
        "expires_in_seconds": TTL_SECONDS,
        "executed": False,
    }


@router.post("/approve-execute")
def approve_and_execute(
    request: ApprovalRequest,
    x_agent_approval_key: str | None = Header(
        default=None,
        alias="X-Agent-Approval-Key",
    ),
):
    check_approval_key(x_agent_approval_key)

    with _lock:
        pending = _pending.get(request.task_id)

        if pending is None:
            raise HTTPException(
                status_code=404,
                detail="Task not found or already used",
            )

        if time.monotonic() >= pending.expires_at:
            del _pending[request.task_id]
            raise HTTPException(
                status_code=410,
                detail="Approval expired",
            )

        expected = (
            "APPROVE "
            + plan_fingerprint(pending.plan)[:12]
        )

        if not secrets.compare_digest(
            request.confirmation, expected
        ):
            raise HTTPException(
                status_code=403,
                detail="Approval text does not match",
            )

        # Consume the task before doing any work.
        del _pending[request.task_id]

    try:
        validate_workspace_file(pending.filename)

        decision = approve_plan(pending.plan, True)
        if not decision.approved:
            raise PermissionError(decision.reason)

        record = create_approval_record(pending.plan)

        result = dispatch_approved_tool(
            plan=pending.plan,
            record=record,
            tool_name="read_workspace_file",
            arguments={"filename": pending.filename},
        )

        return {
            "status": "success",
            "filename": pending.filename,
            "executed": True,
            "output": result.output,
        }

    except Exception:
        # Do not disclose internal paths or stack traces.
        raise HTTPException(
            status_code=409,
            detail="Approved read could not be completed",
        )
