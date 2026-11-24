from dataclasses import dataclass
from app.agent.task_plan import TaskPlan, PlanStatus
from app.agent.plan_validator import validate_task_plan


@dataclass
class ApprovalResult:
    approved: bool
    reason: str


def approve_plan(
    plan: TaskPlan,
    user_approved: bool,
) -> ApprovalResult:

    validation = validate_task_plan(plan)

    if not validation.valid:
        return ApprovalResult(
            approved=False,
            reason="Invalid plan: " + "; ".join(validation.errors),
        )

    if plan.status != PlanStatus.AWAITING_APPROVAL:
        return ApprovalResult(
            approved=False,
            reason="Plan is not awaiting approval",
        )

    if user_approved is not True:
        return ApprovalResult(
            approved=False,
            reason="User approval was not provided",
        )

    plan.status = PlanStatus.APPROVED

    return ApprovalResult(
        approved=True,
        reason="Plan approved",
    )
