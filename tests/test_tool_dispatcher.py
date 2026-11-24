from app.agent.task_plan import TaskPlan, TaskStep, PlanStatus
from app.agent.approval_gate import approve_plan
from app.agent.plan_integrity import create_approval_record
from app.agent.tool_dispatcher import dispatch_approved_tool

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

assert approve_plan(plan, True).approved
record = create_approval_record(plan)

passed = 0

# TEST 1: Approved read
result = dispatch_approved_tool(
    plan, record,
    "read_workspace_file",
    {"filename": "test.txt"},
)
assert result.success
assert "AI Agent test file" in result.output
print("PASS 1: Approved read")
passed += 1

# TEST 2: Unapproved tool
try:
    dispatch_approved_tool(
        plan, record,
        "delete_file",
        {"filename": "test.txt"},
    )
    print("FAIL 2: Unapproved tool executed")
except PermissionError:
    print("PASS 2: Unapproved tool blocked")
    passed += 1

# TEST 3: Wrong filename
try:
    dispatch_approved_tool(
        plan, record,
        "read_workspace_file",
        {"filename": "other.txt"},
    )
    print("FAIL 3: Wrong filename allowed")
except PermissionError:
    print("PASS 3: Wrong filename blocked")
    passed += 1

# TEST 4: Unexpected arguments
try:
    dispatch_approved_tool(
        plan, record,
        "read_workspace_file",
        {"filename": "test.txt", "delete": True},
    )
    print("FAIL 4: Unexpected arguments allowed")
except PermissionError:
    print("PASS 4: Unexpected arguments blocked")
    passed += 1

print(f"RESULT: {passed}/4 tests passed")

if passed != 4:
    raise SystemExit(1)
