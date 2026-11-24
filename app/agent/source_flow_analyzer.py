import ast
import json
import sys
import uuid
from pathlib import Path

from app.agent.static_call_graph import load_verified_sources
from app.agent.variable_flow_engine import analyze_variable_flows


OUTPUT_ROOT = Path("data/source_flow_reports")

TARGETS = {
    "app/agent/core.py": "run_agent",
    "app/agent/memory_agent.py": "run_agent_with_memory",
}


def variable_names(node, context):
    return sorted({
        child.id
        for child in ast.walk(node)
        if isinstance(child, ast.Name)
        and isinstance(child.ctx, context)
    })


def expression(node):
    return ast.unparse(node) if node is not None else ""


def make_event(kind, node, contexts, **details):
    return {
        "kind": kind,
        "line": node.lineno,
        "end_line": getattr(node, "end_lineno", node.lineno),
        "contexts": list(contexts),
        **details,
    }


def analyze_function(source, function_name):
    tree = ast.parse(source)

    matches = [
        node for node in tree.body
        if isinstance(node, (
            ast.FunctionDef,
            ast.AsyncFunctionDef
        ))
        and node.name == function_name
    ]

    if len(matches) != 1:
        raise ValueError(
            f"최상위 함수 정의를 유일하게 확인할 수 없음: "
            f"{function_name}"
        )

    function = matches[0]
    events = []

    def walk_statements(statements, contexts=()):
        for node in statements:
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = (
                    node.targets if isinstance(node, ast.Assign)
                    else [node.target]
                )
                value = node.value

                events.append(make_event(
                    "assignment", node, contexts,
                    targets=[expression(t) for t in targets],
                    reads=(
                        variable_names(value, ast.Load)
                        if value is not None else []
                    ),
                    value=expression(value),
                ))

            elif isinstance(node, ast.AugAssign):
                events.append(make_event(
                    "augmented_assignment", node, contexts,
                    target=expression(node.target),
                    reads=sorted(set(
                        variable_names(node.target, ast.Load)
                        + variable_names(node.value, ast.Load)
                    )),
                    operation=type(node.op).__name__,
                ))

            elif isinstance(node, ast.If):
                condition = expression(node.test)

                events.append(make_event(
                    "condition", node, contexts,
                    test=condition,
                    reads=variable_names(
                        node.test, ast.Load
                    ),
                    has_else=bool(node.orelse),
                ))

                true_context = {
                    "line": node.lineno,
                    "condition": condition,
                    "branch": "true",
                }
                false_context = {
                    "line": node.lineno,
                    "condition": condition,
                    "branch": "false",
                }

                walk_statements(
                    node.body, (*contexts, true_context)
                )
                walk_statements(
                    node.orelse, (*contexts, false_context)
                )

            elif isinstance(node, (
                ast.For, ast.AsyncFor, ast.While
            )):
                test = (
                    expression(node.test)
                    if isinstance(node, ast.While)
                    else expression(node.iter)
                )

                events.append(make_event(
                    "loop", node, contexts,
                    loop_type=type(node).__name__,
                    expression=test,
                ))

                body_context = {
                    "line": node.lineno,
                    "condition": test,
                    "branch": "loop_body",
                }
                else_context = {
                    "line": node.lineno,
                    "condition": test,
                    "branch": "loop_else",
                }

                walk_statements(
                    node.body, (*contexts, body_context)
                )
                walk_statements(
                    node.orelse, (*contexts, else_context)
                )

            elif isinstance(node, ast.Try) or (
                hasattr(ast, "TryStar")
                and isinstance(node, ast.TryStar)
            ):
                handlers = [
                    {
                        "line": handler.lineno,
                        "type": expression(handler.type)
                            if handler.type else "bare_except",
                    }
                    for handler in node.handlers
                ]

                events.append(make_event(
                    "try", node, contexts,
                    handlers=handlers,
                    has_finally=bool(node.finalbody),
                ))

                walk_statements(
                    node.body,
                    (*contexts, {
                        "line": node.lineno,
                        "branch": "try_body",
                    })
                )

                for handler in node.handlers:
                    walk_statements(
                        handler.body,
                        (*contexts, {
                            "line": handler.lineno,
                            "branch": "except",
                            "exception": expression(
                                handler.type
                            ) if handler.type else None,
                        })
                    )

                walk_statements(
                    node.orelse,
                    (*contexts, {
                        "line": node.lineno,
                        "branch": "try_else",
                    })
                )
                walk_statements(
                    node.finalbody,
                    (*contexts, {
                        "line": node.lineno,
                        "branch": "finally",
                    })
                )

            elif isinstance(node, (
                ast.With, ast.AsyncWith
            )):
                events.append(make_event(
                    "resource_scope", node, contexts,
                    scope_type=type(node).__name__,
                    managers=[
                        expression(item.context_expr)
                        for item in node.items
                    ],
                ))
                walk_statements(node.body, contexts)

            elif isinstance(node, ast.Return):
                events.append(make_event(
                    "return", node, contexts,
                    value=expression(node.value),
                    reads=(
                        variable_names(
                            node.value, ast.Load
                        ) if node.value else []
                    ),
                ))

            elif isinstance(node, ast.Raise):
                events.append(make_event(
                    "explicit_raise", node, contexts,
                    exception=expression(node.exc),
                ))

            elif isinstance(node, ast.Assert):
                events.append(make_event(
                    "assert", node, contexts,
                    test=expression(node.test),
                ))

            elif isinstance(node, ast.Expr):
                events.append(make_event(
                    "expression", node, contexts,
                    expression=expression(node.value),
                ))

            elif isinstance(node, (
                ast.FunctionDef,
                ast.AsyncFunctionDef,
                ast.ClassDef
            )):
                events.append(make_event(
                    "nested_definition", node, contexts,
                    name=node.name,
                ))
                # 중첩 함수 내부는 현재 함수에 귀속하지 않음.

            elif isinstance(node, (ast.Break, ast.Continue)):
                events.append(make_event(
                    type(node).__name__.lower(),
                    node, contexts,
                ))

            else:
                events.append(make_event(
                    "other_statement", node, contexts,
                    statement_type=type(node).__name__,
                ))

    walk_statements(function.body)

    variables, flow_links = analyze_variable_flows(function)

    return {
        "function": function_name,
        "definition_line": function.lineno,
        "end_line": function.end_lineno,
        "async": isinstance(
            function, ast.AsyncFunctionDef
        ),
        "events": events,
        "variables": variables,
        "flow_links": flow_links,
        "explicit_raises": sum(
            e["kind"] == "explicit_raise"
            for e in events
        ),
        "try_blocks": sum(
            e["kind"] == "try"
            for e in events
        ),
        "scope": "lexical AST analysis",
    }


def render_markdown(report):
    lines = [
        "# STEP 41-B — 실행 구조·데이터 흐름·예외 분석",
        "",
        f"GitHub commit: `{report['commit']}`",
        "",
        "**주의:** 이 보고서는 정적 구문 분석입니다. "
        "실제 실행 경로를 재현하는 완전한 CFG나 "
        "값의 출처를 증명하는 데이터 흐름 분석은 아닙니다.",
        "",
    ]

    for path, result in report["functions"].items():
        lines.extend([
            f"## {result['function']}()",
            "",
            f"- 파일: `{path}`",
            f"- 정의: {result['definition_line']}"
            f"~{result['end_line']}줄",
            f"- try 구문: {result['try_blocks']}개",
            f"- 명시적 raise 구문: "
            f"{result['explicit_raises']}개",
            "",
            "### 실행 구조 및 조건별 코드",
            "",
        ])

        for event in result["events"]:
            lines.append(
                f"**{event['line']}줄 — "
                f"{event['kind']}**"
            )
            lines.append("")

            if event["kind"] == "condition":
                lines.append(
                    f"- 조건: `{event['test']}`"
                )

            elif event["kind"] == "assignment":
                lines.append(
                    "- 대입 대상: "
                    + ", ".join(
                        f"`{x}`"
                        for x in event["targets"]
                    )
                )
                lines.append(
                    f"- 값 표현식: `{event['value']}`"
                )

            elif event["kind"] == "return":
                lines.append(
                    f"- 반환 표현식: `{event['value']}`"
                )

            elif event["kind"] == "try":
                lines.append(
                    f"- 예외 처리 구문: "
                    f"{event['handlers']}"
                )

            elif event["kind"] == "explicit_raise":
                lines.append(
                    f"- 명시적 예외: "
                    f"`{event['exception']}`"
                )

            else:
                value = event.get(
                    "expression",
                    event.get(
                        "loop_type",
                        event.get("scope_type", "")
                    )
                )
                if value:
                    lines.append(
                        f"- 구문: `{value}`"
                    )

            if event["contexts"]:
                lines.append(
                    "- 소속 분기: `"
                    + json.dumps(
                        event["contexts"],
                        ensure_ascii=False
                    )
                    + "`"
                )

            lines.append("")

        lines.extend([
            "### 변수의 대입·참조 위치",
            "",
            "| 변수 | 대입 줄 | 참조 줄 |",
            "|---|---|---|",
        ])

        for name, usage in result["variables"].items():
            assigned = ", ".join(
                str(x)
                for x in usage["assignment_lines"]
            ) or "-"

            referenced = ", ".join(
                str(x)
                for x in usage["read_lines"]
            ) or "-"

            lines.append(
                f"| `{name}` | {assigned} | {referenced} |"
            )

        lines.extend([
            "",
            "참고: 일부 구조의 변수 참조는 수집 범위에 "
            "포함되지 않을 수 있습니다.",
            "",
        ])

    return "\n".join(lines)


def run(snapshot):
    sources, commit, step37 = load_verified_sources(
        snapshot
    )

    results = {}

    for path, name in TARGETS.items():
        if path not in sources:
            raise ValueError(
                f"분석 대상 파일 없음: {path}"
            )

        source = sources[path].decode("utf-8-sig")
        results[path] = analyze_function(
            source, name
        )

    report = {
        "step": "41-B",
        "commit": commit,
        "snapshot": str(snapshot.resolve()),
        "step37_manifest": str(step37.resolve()),
        "source_files_verified": len(sources),
        "analyzed_functions": len(results),
        "functions": results,
        "status": "success",
        "limitations": [
            "지정된 두 최상위 함수의 구문만 분석",
            "모든 분기 조건의 실제 참·거짓은 미확인",
            "동적 호출 대상과 런타임 예외는 미확인",
            "전체 CFG 및 값의 도달 정의 분석은 미구현",
            "일부 표현식·복합 대입의 변수 사용 수집은 제한적",
        ],
    }

    OUTPUT_ROOT.mkdir(
        parents=True, exist_ok=True
    )

    run_id = uuid.uuid4().hex[:12]
    json_path = OUTPUT_ROOT / f"step41b_{run_id}.json"
    md_path = OUTPUT_ROOT / f"step41b_{run_id}.md"

    with json_path.open(
        "x", encoding="utf-8"
    ) as file:
        json.dump(
            report, file,
            ensure_ascii=False, indent=2
        )

    with md_path.open(
        "x", encoding="utf-8"
    ) as file:
        file.write(
            render_markdown(report)
        )

    print("=== STEP 41-B SOURCE FLOW ANALYSIS ===")
    print("COMMIT:", commit)
    print("VERIFIED SOURCE FILES:", len(sources))
    print("ANALYZED FUNCTIONS:", len(results))

    for path, item in results.items():
        print()
        print("FUNCTION:", item["function"])
        print("FILE:", path)
        print("EVENTS:", len(item["events"]))
        print("TRACKED VARIABLES:", len(item["variables"]))
        print("TRY BLOCKS:", item["try_blocks"])
        print("EXPLICIT RAISES:", item["explicit_raises"])

        for event in item["events"]:
            if event["kind"] in (
                "condition", "return", "try",
                "explicit_raise"
            ):
                print(
                    "  LINE:", event["line"],
                    "TYPE:", event["kind"]
                )

    print()
    print("STATUS:", report["status"])
    print("MARKDOWN:", md_path.resolve())
    print("JSON:", json_path.resolve())
    print("SUCCESS: STEP 41-B STATIC ANALYSIS VERIFIED")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(
            "Usage: python -m "
            "app.agent.source_flow_analyzer SNAPSHOT"
        )
        sys.exit(2)

    try:
        sys.exit(run(Path(sys.argv[1])))
    except Exception as error:
        print("STATUS: failed")
        print("ERROR:", error)
        sys.exit(1)
