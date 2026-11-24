from pathlib import Path

core_path = Path("app/agent/core.py")
registry_path = Path("app/tools/registry.py")

core = core_path.read_text(encoding="utf-8-sig")
registry = registry_path.read_text(encoding="utf-8-sig")

# Fail closed: only the read-only tool types are allowed
# through the legacy entry point.
old_registry = "    return TOOLS[name](**kwargs)"
new_registry = '''    if name not in {"calculator", "list_workspace_files"}:
        raise PermissionError(
            f"Approval required or tool not permitted: {name}"
        )

    return TOOLS[name](**kwargs)'''

old_core = "            result = execute_tool(name, **arguments)"
new_core = '''            if name == "read_workspace_file":
                return {
                    "response": (
                        "파일 읽기 승인이 필요합니다. "
                        "승인 계획을 작성한 후 보호된 실행기를 사용하세요."
                    ),
                    "tool_used": None,
                    "tool_result": None,
                    "pending_tool": {
                        "name": name,
                        "arguments": arguments,
                    },
                }

            try:
                result = execute_tool(name, **arguments)
            except (PermissionError, ValueError, TypeError) as exc:
                return {
                    "response": f"도구 실행 차단: {exc}",
                    "tool_used": None,
                    "tool_result": None,
                }'''

if registry.count(old_registry) != 1:
    raise RuntimeError("registry.py 수정 위치가 일치하지 않습니다")

if core.count(old_core) != 1:
    raise RuntimeError("core.py 수정 위치가 일치하지 않습니다")

if not core.startswith("import httpx\n"):
    raise RuntimeError("core.py의 import 구조가 예상과 다릅니다")

registry_new = registry.replace(old_registry, new_registry)
core_new = core.replace(old_core, new_core)
core_new = core_new.replace(
    "import httpx\n",
    "import json\nimport httpx\n",
    1,
)

# Compile in memory before writing either file.
compile(core_new, str(core_path), "exec")
compile(registry_new, str(registry_path), "exec")

registry_path.write_text(registry_new, encoding="utf-8")
core_path.write_text(core_new, encoding="utf-8")

print("SUCCESS: core.py / registry.py 통합 수정")
