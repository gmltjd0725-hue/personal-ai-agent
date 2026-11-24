cd "$HOME\Downloads\personal_ai_agent"

@'
import ast
import shutil
from pathlib import Path
from datetime import datetime

path = Path("tests/test_approved_read_manual.py")

if not path.exists():
    raise SystemExit("STOP: Manual test file not found")

original = path.read_text(encoding="utf-8-sig")

tree = ast.parse(original)

if 'if __name__ == "__main__":' in original:
    raise SystemExit("STOP: Main guard already exists")

lines = original.splitlines(keepends=True)

target = None

for node in tree.body:
    if not isinstance(node, ast.Assign):
        continue

    if not any(
        isinstance(t, ast.Name) and t.id == "record"
        for t in node.targets
    ):
        continue

    if (
        isinstance(node.value, ast.Call)
        and isinstance(node.value.func, ast.Name)
        and node.value.func.id == "request_human_approval"
    ):
        target = node.lineno
        break

if target is None:
    raise SystemExit("STOP: Approval call not found")

before = "".join(lines[:target - 1])
after = "".join(lines[target - 1:])

indented = "".join(
    "    " + line if line.strip() else line
    for line in after.splitlines(keepends=True)
)

updated = (
    before
    + "\ndef main():\n"
    + indented
    + "\n\nif __name__ == \"__main__\":\n"
    + "    main()\n"
)

compile(updated, str(path), "exec")

backup = path.with_name(
    path.name
    + ".backup_"
    + datetime.now().strftime("%Y%m%d_%H%M%S_%f")
)

shutil.copy2(path, backup)

try:
    path.write_text(updated, encoding="utf-8")
    ast.parse(path.read_text(encoding="utf-8"))
except Exception:
    shutil.copy2(backup, path)
    raise

print("SUCCESS: MANUAL APPROVAL TEST ISOLATED")
print("BACKUP:", backup)
print("APPROVAL LOGIC: PRESERVED")
print("AUTOMATIC APPROVAL: NOT ADDED")
'@ | .\.venv\Scripts\python.exe -