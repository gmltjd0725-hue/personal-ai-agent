from app.agent.task_plan import TaskPlan, TaskStep, PlanStatus
from app.agent.approval_gate import approve_plan
from app.agent.plan_integrity import create_approval_record
from app.agent.guarded_executor import execute_approved_read

plan = TaskPlan(
    user_request="Read test.txt",
    objective="Read test.txt",
    steps=[
        TaskStep(
            step_id=1,
            description="Read workspace file: test.txt",
            tool_name="read_workspace_file",
            requires_approval=True,
        )
    ],
    status=PlanStatus.AWAITING_APPROVAL,
)

# Test setup only: simulate an approved plan.
result = approve_plan(plan, True)
assert result.approved
record = create_approval_record(plan)

# Modify the plan after approval.
plan.steps[0].description = "Delete test.txt"

try:
    execute_approved_read(plan, record, "test.txt")
    print("FAILED: Modified plan was allowed")
except PermissionError as exc:
    print("SUCCESS: Modified plan blocked")
    print("Reason:", exc)
