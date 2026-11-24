from app.agent.core import calculator
from app.tools.registry import execute_tool, list_tools


def check(label, test):
    try:
        assert test()
        print("PASS:", label)
        return True
    except Exception as exc:
        print("FAIL:", label, type(exc).__name__, str(exc))
        return False


def blocked(name, **kwargs):
    try:
        execute_tool(name, **kwargs)
        return False
    except PermissionError:
        return True


tests = [
    ("Calculator allowed",
     lambda: execute_tool("calculator", a=10, b=20) == 30),

    ("File read without approval blocked",
     lambda: blocked("read_workspace_file", filename="test.txt")),

    ("Unregistered tool rejected",
     lambda: "delete_file" not in list_tools()),

    ("Workspace list remains available",
     lambda: isinstance(execute_tool("list_workspace_files"), list)),
]

passed = sum(check(label, test) for label, test in tests)

print(f"RESULT: {passed}/{len(tests)}")

if passed != len(tests):
    raise SystemExit(1)
