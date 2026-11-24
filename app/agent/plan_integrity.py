import hashlib
import json
from dataclasses import dataclass

from app.agent.task_plan import TaskPlan, PlanStatus
from app.agent.plan_validator import validate_task_plan


def plan_fingerprint(plan: TaskPlan) -> str:
    data = {
        "user_request": plan.user_request,
        "objective": plan.objective,
        "steps": [
            {
                "step_id": step.step_id,
                "description": step.description,
                "tool_name": step.tool_name,
                "requires_approval": step.requires_approval,
            }
            for step in plan.steps
        ],
    }

    encoded = json.dumps(
        data,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")

    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True)
class ApprovalRecord:
    plan_hash: str


def create_approval_record(plan: TaskPlan) -> ApprovalRecord:
    if plan.status != PlanStatus.APPROVED:
        raise ValueError("Plan has not been approved")

    validation = validate_task_plan(plan)
    if not validation.valid:
        raise ValueError("Invalid approved plan")

    return ApprovalRecord(plan_hash=plan_fingerprint(plan))


def verify_approved_plan(
    plan: TaskPlan,
    record: ApprovalRecord,
) -> bool:
    if plan.status != PlanStatus.APPROVED:
        return False

    if not validate_task_plan(plan).valid:
        return False

    return plan_fingerprint(plan) == record.plan_hash
