from app.agent.task_plan import TaskPlan, TaskStep, PlanStatus
from app.agent.approval_gate import approve_plan
from app.agent.plan_integrity import create_approval_record
from app.agent.guarded_executor import execute_approved_read


def make_approved_plan():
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

    # Test fixture: simulate approval without interactive input.
    result = approve_plan(plan, True)
    assert result.approved

    record = create_approval_record(plan)
    return plan, record


passed = 0
total = 4

plan, record = make_approved_plan()

# Test 1: Approved filename
try:
    content = execute_approved_read(plan, record, "test.txt")
    assert "AI Agent test file" in content
    print("PASS 1: Approved file read")
    passed += 1
except Exception as exc:
    print("FAIL 1:", type(exc).__name__, str(exc))


# Test 2: Different filename
try:
    execute_approved_read(plan, record, "other.txt")
    print("FAIL 2: Different file was allowed")
except PermissionError:
    print("PASS 2: Different file blocked")
    passed += 1


# Test 3: Path traversal
try:
    execute_approved_read(plan, record, "../test.txt")
    print("FAIL 3: Path traversal was allowed")
except PermissionError:
    print("PASS 3: Path traversal blocked")
    passed += 1


# Test 4: Modified plan
plan.steps[0].description = "Delete test.txt"

try:
    execute_approved_read(plan, record, "test.txt")
    print("FAIL 4: Modified plan was allowed")
except PermissionError:
    print("PASS 4: Modified plan blocked")
    passed += 1


print(f"RESULT: {passed}/{total} tests passed")

if passed != total:
    raise SystemExit(1)
