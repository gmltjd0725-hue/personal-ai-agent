import ast
from app.agent.github_code_search import list_python_files, read_blob

TARGETS = {
    "app/agent/core.py",
    "app/agent/memory_agent.py",
}


def parse_module(path, source):
    tree = ast.parse(source, filename=path)
    functions = {
        node.name: node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    imports = {}

    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            for alias in node.names:
                if alias.name != "*":
                    imports[alias.asname or alias.name] = (
                        node.module.replace(".", "/") + ".py",
                        alias.name,
                    )

    return {"functions": functions, "imports": imports}


def analyze_sources(sources):
    parsed = {
        path: parse_module(path, source)
        for path, source in sources.items()
    }
    definitions = []
    calls = []

    for path, data in parsed.items():
        for name, node in data["functions"].items():
            definitions.append({
                "file": path,
                "function": name,
                "line": node.lineno,
            })

            for child in ast.walk(node):
                if not isinstance(child, ast.Call):
                    continue
                if not isinstance(child.func, ast.Name):
                    continue

                called = child.func.id

                if called in data["imports"]:
                    target_file, target_name = data["imports"][called]
                elif called in data["functions"]:
                    target_file, target_name = path, called
                else:
                    continue

                target = parsed.get(target_file)
                if target is None or target_name not in target["functions"]:
                    continue

                calls.append({
                    "caller": name,
                    "caller_file": path,
                    "callee": target_name,
                    "callee_file": target_file,
                    "line": child.lineno,
                })

    return {"definitions": definitions, "calls": calls}


def fetch_and_analyze():
    entries = [
        (path, sha)
        for path, sha in list_python_files()
        if path in TARGETS
    ]

    found = {path for path, _ in entries}

    if found != TARGETS:
        raise RuntimeError(
            "GitHub main branch is missing required files: "
            + str(sorted(TARGETS - found))
        )

    sources = {
        path: read_blob(sha)
        for path, sha in entries
    }

    return analyze_sources(sources)


def format_answer(result):
    lines = ["=== 실제 GitHub 코드의 호출 관계 ==="]

    relevant = [
        item for item in result["calls"]
        if item["caller"] == "run_agent_with_memory"
        and item["callee"] == "run_agent"
        and item["caller_file"] == "app/agent/memory_agent.py"
        and item["callee_file"] == "app/agent/core.py"
    ]

    if relevant:
        for item in relevant:
            lines.append(
                f"{item['caller']}() "
                f"[{item['caller_file']}:{item['line']}]"
            )
            lines.append("    ↓ 호출")
            target = next(
                d for d in result["definitions"]
                if d["file"] == item["callee_file"]
                and d["function"] == item["callee"]
            )
            lines.append(
                f"{item['callee']}() "
                f"[{target['file']}:{target['line']}]"
            )
        lines.append("VERIFIED CALL DIRECTION: PASS")
    else:
        lines.append("해당 직접 호출 관계를 확인하지 못했습니다.")
        lines.append("VERIFIED CALL DIRECTION: NOT CONFIRMED")

    return "\n".join(lines)
