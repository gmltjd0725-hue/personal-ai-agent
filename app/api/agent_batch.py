import os
import secrets
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

from app.agent.multi_step_executor import (
    create_batch_plan,
    parse_batch_request,
    _validated_filenames,
)
from app.agent.multi_file_workflow import validate_workspace_file
from app.agent.approval_gate import approve_plan
from app.agent.plan_integrity import (
    plan_fingerprint,
    create_approval_record,
)
from app.agent.persistent_executor import (
    execute_persistent_plan,
    DEFAULT_DB,
)

router = APIRouter(prefix="/agent/batch", tags=["Batch Agent"])
_lock = threading.Lock()
_pending = {}
TTL = 300


@dataclass
class Pending:
    plan: object
    expires: float


class BatchRequest(BaseModel):
    message: str = Field(min_length=1, max_length=500)


class ExecuteRequest(BaseModel):
    task_id: str = Field(min_length=1, max_length=200)
    confirmation: str = Field(min_length=1, max_length=100)


def require_key(provided):
    expected = os.environ.get("AGENT_APPROVAL_KEY", "")

    if len(expected) < 32:
        raise HTTPException(
            status_code=503,
            detail="Approval key not configured",
        )

    if not provided or not secrets.compare_digest(
        expected, provided
    ):
        raise HTTPException(
            status_code=403,
            detail="Invalid credentials",
        )


@router.post("/prepare")
def prepare(
    request: BatchRequest,
    x_agent_approval_key: str | None = Header(
        default=None,
        alias="X-Agent-Approval-Key",
    ),
):
    require_key(x_agent_approval_key)

    try:
        filenames = parse_batch_request(request.message)

        for name in filenames:
            validate_workspace_file(name)

        plan = create_batch_plan(request.message)
        _validated_filenames(plan)

    except (ValueError, PermissionError, FileNotFoundError):
        return {
            "status": "rejected",
            "executed": False,
        }

    task_id = secrets.token_urlsafe(24)

    with _lock:
        now = time.monotonic()

        for key, item in list(_pending.items()):
            if item.expires <= now:
                del _pending[key]

        _pending[task_id] = Pending(
            plan=plan,
            expires=now + TTL,
        )

    return {
        "status": "awaiting_approval",
        "task_id": task_id,
        "filenames": filenames,
        "steps": [
            step.description for step in plan.steps
        ],
        "confirmation": (
            "APPROVE " + plan_fingerprint(plan)[:12]
        ),
        "expires_in_seconds": TTL,
        "executed": False,
    }


@router.post("/approve-execute")
def approve_execute(
    request: ExecuteRequest,
    x_agent_approval_key: str | None = Header(
        default=None,
        alias="X-Agent-Approval-Key",
    ),
):
    require_key(x_agent_approval_key)

    with _lock:
        pending = _pending.get(request.task_id)

        if pending is None:
            raise HTTPException(
                status_code=404,
                detail="Unknown or used task",
            )

        if time.monotonic() >= pending.expires:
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
            expected, request.confirmation
        ):
            raise HTTPException(
                status_code=403,
                detail="Confirmation mismatch",
            )

        # Single use: consume before execution.
        del _pending[request.task_id]

    try:
        filenames = _validated_filenames(pending.plan)

        for name in filenames:
            validate_workspace_file(name)

        decision = approve_plan(pending.plan, True)

        if not decision.approved:
            raise PermissionError("Approval rejected")

        record = create_approval_record(pending.plan)

        db = os.environ.get("AGENT_APPROVAL_DB")
        db_path = Path(db) if db else DEFAULT_DB

        result = execute_persistent_plan(
            pending.plan,
            record,
            db_path,
        )

        if result.get("status") != "success":
            return {
                "status": "failed",
                "completed_steps": result.get(
                    "completed_steps", 0
                ),
                "failed_step": result.get("failed_step"),
                "executed": True,
            }

        return {
            "status": "success",
            "completed_steps": result["completed_steps"],
            "results": result["results"],
            "executed": True,
        }

    except Exception:
        raise HTTPException(
            status_code=409,
            detail="Batch execution failed",
        )
