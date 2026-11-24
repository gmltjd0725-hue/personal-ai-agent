import ast
from dataclasses import dataclass

from app.agent.github_code_search import (
    list_python_files,
    read_blob,
)

TARGETS = {
    "app/agent/core.py": "run_agent",
    "app/agent/memory_agent.py": "run_agent_with_memory",
}

KNOWN_OPERATIONS = {
    "get_recent_tasks": "이전 작업 기록을 조회하는 함수를 호출합니다.",
    "run_agent": "기본 AI 처리 함수를 호출합니다.",
    "save_task": "작업 결과를 저장하는 함수를 호출합니다.",
    "client.post": "HTTP POST 요청을 실행합니다.",
    "response.raise_for_status": "HTTP 응답 상태를 검사하는 메서드를 호출합니다.",
}

MAX_CALLS = 25
MAX_BRANCHES = 12
MAX_RETURNS = 10


@dataclass(frozen=True)
class Finding:
    line: int
    category: str
    detail: str
    code: str


def function_node(source, path, name):
    tree = ast.parse(source, filename=path)

    for node in tree.body:
        if isinstance(
            node, (ast.FunctionDef, ast.AsyncFunctionDef)
        ) and node.name == name:
            return tree, node

    raise ValueError(f"함수 정의를 찾지 못함: {path}:{name}")


def call_name(node):
    if isinstance(node, ast.Name):
        return node.id

    if isinstance(node, ast.Attribute):
        prefix = call_name(node.value)
        return f"{prefix}.{node.attr}" if prefix else node.attr

    return ""


def source_line(lines, number):
    if 1 <= number <= len(lines):
        return lines[number - 1].strip()[:240]

    return ""


def analyze_function(path, source, name):
    tree, func = function_node(source, path, name)
    lines = source.splitlines()
    findings = []
    arguments = [arg.arg for arg in func.args.args]

    # 함수 본문의 호출, 조건, 반환을 코드 구조로 확인
    calls = sorted(
        (
            node for node in ast.walk(func)
            if isinstance(node, ast.Call)
        ),
        key=lambda node: (node.lineno, node.col_offset),
    )

    for call in calls[:MAX_CALLS]:
        target = call_name(call.func)

        if not target:
            continue

        description = KNOWN_OPERATIONS.get(
            target,
            f"`{target}()` 호출이 존재합니다."
        )

        findings.append(
            Finding(
                call.lineno,
                "함수 호출",
                description,
                source_line(lines, call.lineno),
            )
        )

    branches = sorted(
        (
            node for node in ast.walk(func)
            if isinstance(node, (ast.If, ast.IfExp))
        ),
        key=lambda node: node.lineno,
    )

    for branch in branches[:MAX_BRANCHES]:
        condition = ast.unparse(branch.test)

        findings.append(
            Finding(
                branch.lineno,
                "조건문",
                f"`{condition}` 조건을 검사합니다. "
                "실제 분기 동작은 아래 코드와 함께 확인해야 합니다.",
                source_line(lines, branch.lineno),
            )
        )

    returns = sorted(
        (
            node for node in ast.walk(func)
            if isinstance(node, ast.Return)
        ),
        key=lambda node: node.lineno,
    )

    for statement in returns[:MAX_RETURNS]:
        expression = (
            ast.unparse(statement.value)
            if statement.value is not None
            else "None"
        )

        findings.append(
            Finding(
                statement.lineno,
                "반환",
                f"`{expression[:180]}` 값을 반환합니다.",
                source_line(lines, statement.lineno),
            )
        )

    findings.sort(
        key=lambda item: (item.line, item.category)
    )

    return {
        "file": path,
        "name": name,
        "line": func.lineno,
        "end_line": func.end_lineno,
        "async": isinstance(func, ast.AsyncFunctionDef),
        "arguments": arguments,
        "findings": findings,
    }


def verified_relation(sources):
    core_path = "app/agent/core.py"
    memory_path = "app/agent/memory_agent.py"

    core_tree, core_func = function_node(
        sources[core_path], core_path, "run_agent"
    )

    memory_tree, memory_func = function_node(
        sources[memory_path],
        memory_path,
        "run_agent_with_memory",
    )

    import_confirmed = any(
        isinstance(node, ast.ImportFrom)
        and node.module == "app.agent.core"
        and node.level == 0
        and any(
            alias.name == "run_agent"
            and (alias.asname or alias.name) == "run_agent"
            for alias in node.names
        )
        for node in memory_tree.body
    )

    matches = sorted(
        (
            call for call in ast.walk(memory_func)
            if isinstance(call, ast.Call)
            and isinstance(call.func, ast.Name)
            and call.func.id == "run_agent"
        ),
        key=lambda item: item.lineno,
    )

    if not import_confirmed or not matches:
        return None

    return {
        "caller": "run_agent_with_memory",
        "callee": "run_agent",
        "caller_file": memory_path,
        "callee_file": core_path,
        "call_line": matches[0].lineno,
        "definition_line": core_func.lineno,
    }


def analyze_sources(sources):
    if set(sources) != set(TARGETS):
        raise ValueError("필수 GitHub 소스코드가 부족합니다.")

    functions = [
        analyze_function(path, sources[path], name)
        for path, name in TARGETS.items()
    ]

    return {
        "functions": functions,
        "relation": verified_relation(sources),
    }


def fetch_sources():
    files = dict(list_python_files())
    missing = sorted(set(TARGETS) - set(files))

    if missing:
        raise FileNotFoundError(
            "GitHub 파일 없음: " + ", ".join(missing)
        )

    return {
        path: read_blob(files[path])
        for path in TARGETS
    }


def build_report(analysis):
    parts = [
        "=== 실제 코드에 근거한 상세 설명 ===",
        "분석 방식: Python AST",
        "AI 추측으로 추가한 내용: 없음",
    ]

    for info in analysis["functions"]:
        parts.append(
            f"\n■ {info['name']}()"
            f"\n파일: {info['file']}"
            f"\n정의 위치: {info['line']}-{info['end_line']}줄"
        )

        if info["arguments"]:
            parts.append(
                "입력 인자: "
                + ", ".join(info["arguments"])
            )
        else:
            parts.append("입력 인자: 없음")

        parts.append(
            "비동기 함수: "
            + ("예" if info["async"] else "아니요")
        )

        if not info["findings"]:
            parts.append("추출된 호출·조건·반환 정보 없음")
            continue

        parts.append("\n[코드에서 확인한 동작]")

        for item in info["findings"]:
            parts.append(
                f"{item.line}줄 [{item.category}] "
                f"{item.detail}\n"
                f"  원본: {item.code}"
            )

    parts.append("\n=== 함수 간 호출 관계 ===")

    relation = analysis["relation"]

    if relation:
        parts.append(
            f"{relation['caller']}() "
            f"[{relation['caller_file']}:"
            f"{relation['call_line']}]"
        )
        parts.append("    ↓ 호출")
        parts.append(
            f"{relation['callee']}() "
            f"[{relation['callee_file']}:"
            f"{relation['definition_line']}]"
        )
        parts.append("CALL DIRECTION: VERIFIED")
    else:
        parts.append(
            "직접 호출 관계를 확인하지 못했습니다."
        )
        parts.append("CALL DIRECTION: NOT CONFIRMED")

    parts.append(
        "\n주의: 이 설명은 코드에 존재하는 구조를 "
        "설명합니다. 실제 실행 성공, 개발 의도, "
        "성능 및 모든 동적 호출은 검증하지 않았습니다."
    )

    return "\n".join(parts)
