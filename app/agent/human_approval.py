from app.agent.task_plan import TaskPlan, PlanStatus
from app.agent.plan_validator import validate_task_plan
from app.agent.approval_gate import approve_plan
from app.agent.plan_integrity import (
    plan_fingerprint,
    create_approval_record,
)


def request_human_approval(plan: TaskPlan):
    if plan.status != PlanStatus.AWAITING_APPROVAL:
        raise ValueError("Plan is not awaiting approval")

    validation = validate_task_plan(plan)

    if not validation.valid:
        raise ValueError(
            "Invalid plan: " + "; ".join(validation.errors)
        )

    fingerprint = plan_fingerprint(plan)
    confirmation = f"APPROVE {fingerprint[:12]}"

    print("\n=== WORK PLAN ===")
    print("Request:", plan.user_request)
    print("Objective:", plan.objective)

    for step in plan.steps:
        print(
            f"Step {step.step_id}: {step.description}"
        )
        print("Tool:", step.tool_name)

    print("\nPlan SHA-256:", fingerprint)
    print("Type to approve:", confirmation)
    print("Type anything else to reject.")

    answer = input("\nApproval: ").strip()

    if answer != confirmation:
        print("DENIED: User did not approve")
        return None

    # Recheck the plan before recording approval.
    if plan_fingerprint(plan) != fingerprint:
        print("DENIED: Plan changed")
        return None

    result = approve_plan(plan, True)

    if not result.approved:
        print("DENIED:", result.reason)
        return None

    record = create_approval_record(plan)

    print("APPROVED: Approval record created")
    return record
