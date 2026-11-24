import ast
import re

from app.agent.source_flow_analyzer import analyze_function


def build_ast_context(question, sources, max_chars=6000):
    """
    GitHub 원본 전체에서 질문에 명시된 최상위 함수를 분석한다.

    sources:
        {"app/agent/core.py": "전체 소스코드"}

    반환:
        AST 기반 사실 요약 문자열.

    한계:
        정적 구문 분석이며 실행 성공을 증명하지 않는다.
    """
    if not isinstance(question, str):
        raise TypeError("question must be str")

    if not isinstance(sources, dict):
        raise TypeError("sources must be dict")

    if max_chars < 200:
        raise ValueError("max_chars too small")

    parsed = {}
    requested = []

    for path, source in sorted(sources.items()):
        if not path.endswith(".py"):
            continue

        if isinstance(source, bytes):
            source = source.decode("utf-8-sig")

        try:
            tree = ast.parse(source)
        except (SyntaxError, UnicodeError, TypeError):
            continue

        functions = {
            node.name: node
            for node in tree.body
            if isinstance(node, (
                ast.FunctionDef,
                ast.AsyncFunctionDef
            ))
        }

        parsed[path] = (source, functions)

        for name in functions:
            pattern = r"\b" + re.escape(name) + r"\b"

            if re.search(pattern, question):
                requested.append((path, name))

    # 선택된 함수가 없으면 추측해서 연결하지 않는다.
    if not requested:
        return (
            "AST 분석 대상 함수 미확인. "
            "코드 구조에 관한 사실을 임의로 생성하지 않음."
        )

    requested_names = {
        name for _, name in requested
    }

    sections = [
        "=== AST 구조 분석 근거 ===",
        "아래 내용은 실제 소스의 정적 구문 구조다.",
        "실행 결과와 의미적 정확성이 증명된 것은 아니다.",
    ]

    for path, name in sorted(set(requested)):
        source, functions = parsed[path]
        node = functions[name]

        analysis = analyze_function(source, name)

        lines = [
            f"\n파일: {path}",
            f"함수: {name}()",
            f"정의 위치: {node.lineno}-{node.end_lineno}",
        ]

        for event in analysis["events"]:
            line = event["line"]
            kind = event["kind"]

            if kind == "condition":
                lines.append(
                    f"{line}줄 조건: {event['test']}"
                )

            elif kind == "return":
                lines.append(
                    f"{line}줄 반환: "
                    + event["value"][:450]
                )

            elif kind == "assignment":
                targets = event.get("targets", [])

                if any(
                    target in ("result", "task_id")
                    for target in targets
                ):
                    lines.append(
                        f"{line}줄 대입 "
                        f"{', '.join(targets)} = "
                        + event["value"][:450]
                    )

            elif kind == "loop":
                lines.append(
                    f"{line}줄 반복: "
                    f"{event['loop_type']} "
                    f"{event['expression']}"
                )

            elif kind == "try":
                lines.append(
                    f"{line}줄 try 구문: "
                    f"{event['handlers']}"
                )

            elif kind == "explicit_raise":
                lines.append(
                    f"{line}줄 명시적 raise: "
                    f"{event['exception']}"
                )

        # 선택된 함수들 사이의 직접 호출식만 기록.
        # ast.walk는 중첩 함수까지 탐색하므로,
        # 중첩 정의가 있으면 해당 함수는 호출 분석에서 제외.
        nested = [
            child for child in ast.walk(node)
            if child is not node
            and isinstance(child, (
                ast.FunctionDef,
                ast.AsyncFunctionDef,
                ast.ClassDef,
                ast.Lambda,
            ))
        ]

        if nested:
            lines.append(
                "내부 정의가 존재하여 "
                "함수 간 직접 호출 관계 자동 확정 보류"
            )
        else:
            for child in ast.walk(node):
                if not isinstance(child, ast.Call):
                    continue

                if (
                    isinstance(child.func, ast.Name)
                    and child.func.id in requested_names
                ):
                    lines.append(
                        f"{child.lineno}줄 직접 호출식: "
                        f"{name}() -> {child.func.id}()"
                    )

        lines.append(
            "주의: AST에 기록된 호출식은 "
            "실제 실행 여부를 증명하지 않는다."
        )

        sections.append("\n".join(lines))

    output = "\n".join(sections)

    if len(output) > max_chars:
        return (
            output[:max_chars]
            + "\n[AST CONTEXT TRUNCATED: "
            "일부 근거가 생략되어 전체 분석 불가]"
        )

    return output
