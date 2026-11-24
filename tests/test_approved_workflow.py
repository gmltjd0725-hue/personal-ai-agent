from unittest.mock import patch

from app.agent.approved_workflow import (
    build_read_plan,
    run_approved_request,
)
from app.agent.plan_integrity import plan_fingerprint


passed = 0
total = 4


def check(label, condition):
    global passed

    if condition:
        passed += 1
        print("PASS:", label)
    else:
        print("FAIL:", label)


# TEST 1: Valid natural language request
plan = build_read_plan("test.txt 파일 읽어줘")
check(
    "Natural language parsed",
    len(plan.steps) == 1
    and plan.steps[0].tool_name == "read_workspace_file",
)


# TEST 2: Ambiguous request rejected
result = run_approved_request("파일 좀 정리해줘")
check(
    "Ambiguous request blocked",
    result["status"] == "needs_clarification",
)


# TEST 3: Rejected approval
with patch("builtins.input", return_value="NO"):
    result = run_approved_request("test.txt 파일 읽어줘")

check(
    "Unapproved execution blocked",
    result["status"] == "denied",
)


# TEST 4: Valid approval and actual read
plan = build_read_plan("test.txt 파일 읽어줘")
confirmation = "APPROVE " + plan_fingerprint(plan)[:12]

with patch("builtins.input", return_value=confirmation):
    result = run_approved_request("test.txt 파일 읽어줘")

check(
    "Approved file read executed",
    result["status"] == "success"
    and "AI Agent test file" in result["output"],
)


print(f"\nRESULT: {passed}/{total} tests passed")

if passed != total:
    raise SystemExit(1)
