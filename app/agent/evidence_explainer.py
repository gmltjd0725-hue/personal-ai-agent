import ast
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.agent.static_call_graph import (
    OUTPUT_ROOT as GRAPH_ROOT,
    analyze_sources,
    load_verified_sources,
)


OUTPUT_ROOT = Path("data/evidence_explanations")


def code_lines(source, start, end):
    lines = source.splitlines()
    if start < 1 or end > len(lines) or start > end:
        raise ValueError("Invalid source line range")

    return "\n".join(
        f"{i:4}  {lines[i - 1]}"
        for i in range(start, end + 1)
    )


def call_node(source, item):
    tree = ast.parse(source)
    matches = []

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue

        if node.lineno != item["call_line"]:
            continue

        expression = ast.unparse(node.func)

        if expression == item["expression"]:
            matches.append(node)

    if not matches:
        raise ValueError(
            f"Missing call: {item['caller_file']}:"
            f"{item['call_line']}"
        )

    # 같은 줄에 동일 이름 호출이 여러 개면 임의로 선택하지 않는다.
    if len(matches) != 1:
        raise ValueError("Ambiguous call occurrence")

    return matches[0]


def branch_explanation(branches):
    if not branches:
        return "정적 분석에서 기록된 if 분기 조건이 없습니다."

    parts = []

    for branch in branches:
        condition = branch["condition"]
        choice = branch["branch"]
        line = branch["line"]

        if choice == "true":
            parts.append(
                f"{line}줄의 `{condition}` 조건이 "
                "참인 분기에 포함됩니다."
            )
        else:
            parts.append(
                f"{line}줄의 `{condition}` 조건이 "
                "거짓인 분기에 포함됩니다."
            )

    return " ".join(parts)


def describe_call(item):
    caller = item["caller"].split(".")[-1]
    callee = item["target"].split(".")[-1]

    arguments = item["arguments"]
    keywords = item["keyword_arguments"]

    inputs = []

    for value in arguments:
        inputs.append(f"`{value}`")

    for key, value in keywords.items():
        inputs.append(f"`{key}={value}`")

    input_text = ", ".join(inputs) if inputs else "위치·키워드 인자 없음"

    receiver = item["received_in"]

    if receiver == "return":
        result_text = "호출식이 return 문의 결과에 포함됩니다."
    elif receiver:
        result_text = (
            f"호출식이 `{receiver}`에 값을 대입하는 "
            "구문 안에 있습니다."
        )
    else:
        result_text = (
            "호출 결과를 특정 변수에 저장한다는 사실은 "
            "이 기록만으로 확인되지 않았습니다."
        )

    return {
        "caller": (
            f"`{caller}()`에서 `{callee}()`를 "
            "호출하는 코드가 존재합니다."
        ),
        "inputs": f"전달 코드에 표시된 인자: {input_text}.",
        "receiver": result_text,
        "branch": branch_explanation(
            item["conditional_context"]
        ),
        "caution": (
            "이는 정적 코드 구조에 관한 설명이며, "
            "실제 실행 여부나 외부 함수의 실행 성공을 "
            "증명하지 않습니다."
        ),
    }


def find_later_uses(source, function_name, variable, after_line):
    if not variable or not variable.isidentifier():
        return []

    tree = ast.parse(source)
    uses = []

    # 현재 버전은 최상위 함수만 분석한다.
    for func in tree.body:
        if not isinstance(
            func, (ast.FunctionDef, ast.AsyncFunctionDef)
        ):
            continue

        if func.name != function_name:
            continue

        for node in ast.walk(func):
            if isinstance(
                node, (ast.FunctionDef, ast.AsyncFunctionDef)
            ) and node is not func:
                continue

            if (
                isinstance(node, ast.Name)
                and isinstance(node.ctx, ast.Load)
                and node.id == variable
                and node.lineno > after_line
            ):
                uses.append(node.lineno)

    return sorted(set(uses))


def build_entries(sources, graph):
    entries = []

    for item in graph["resolved_calls"]:
        path = item["caller_file"]
        source = sources[path].decode("utf-8-sig")

        node = call_node(source, item)
        evidence = code_lines(
            source,
            node.lineno,
            node.end_lineno
        )

        explanation = describe_call(item)

        receiver = item["received_in"]
        func_name = item["caller"].split(".")[-1]

        later_uses = find_later_uses(
            source,
            func_name,
            receiver,
            node.end_lineno
        )

        entries.append({
            "caller": item["caller"],
            "target": item["target"],
            "caller_file": path,
            "target_file": item["target_file"],
            "definition_line": item["target_definition_line"],
            "call_line": item["call_line"],
            "code": evidence,
            "explanation": explanation,
            "later_variable_use_lines": later_uses,
            "verification": "static_source_evidence",
        })

    return entries


def render_markdown(report):
    lines = [
        "# STEP 39 — 근거 기반 코드 상세 설명",
        "",
        f"- GitHub commit: `{report['commit']}`",
        f"- 분석 파일: {report['source_files']}개",
        f"- 확인된 직접 호출: {len(report['entries'])}개",
        f"- 해석되지 않은 호출: {report['unresolved_calls']}개",
        "",
        "이 보고서는 실제 원본 코드와 AST 분석 결과를 "
        "기준으로 작성했습니다.",
        "실행 성공, 동적 호출, 외부 라이브러리의 내부 동작은 "
        "확정하지 않습니다.",
        "",
    ]

    for number, entry in enumerate(report["entries"], 1):
        explanation = entry["explanation"]

        lines.extend([
            f"## {number}. {entry['caller']} → {entry['target']}",
            "",
            f"**원본 위치:** "
            f"`{entry['caller_file']}:{entry['call_line']}`",
            "",
            "**실제 원본 코드**",
            "",
            "````python",
            entry["code"],
            "````",
            "",
            "**코드 설명**",
            "",
            f"- 호출 관계: {explanation['caller']}",
            f"- 전달 인자: {explanation['inputs']}",
            f"- 결과 처리: {explanation['receiver']}",
            f"- 실행 조건: {explanation['branch']}",
        ])

        uses = entry["later_variable_use_lines"]

        if uses:
            lines.append(
                "- 같은 함수 내부의 이후 변수 사용 위치: "
                + ", ".join(f"{line}줄" for line in uses)
                + ". 이 목록은 실제 실행 경로를 의미하지 않습니다."
            )

        lines.extend([
            f"- 검증 한계: {explanation['caution']}",
            "",
        ])

    lines.extend([
        "## 분석 범위와 한계",
        "",
        "- 직접 연결된 최상위 Python 함수 호출을 설명합니다.",
        "- 호출 대상이 확인되지 않은 외부·동적 호출은 "
        "확정된 관계로 표시하지 않습니다.",
        "- 이후 변수 사용 위치는 구문상의 참조이며, "
        "실행 경로의 완전한 데이터 흐름은 아닙니다.",
        "- 전체 함수 본문의 모든 명령문을 설명하는 단계는 "
        "아닙니다. 이 범위는 이후 단계에서 확장합니다.",
        "",
    ])

    return "\n".join(lines)


def find_graph(commit, source_count):
    candidates = []

    for path in GRAPH_ROOT.glob("step38_*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))

        if (
            data.get("status") == "success"
            and data.get("source_commit") == commit
            and data.get("verified_source_files") == source_count
        ):
            candidates.append((path, data))

    if not candidates:
        raise ValueError(
            "Matching STEP 38 report was not found"
        )

    candidates.sort(key=lambda item: item[0].stat().st_mtime)
    return candidates[-1]


def main(snapshot):
    sources, commit, step37 = load_verified_sources(snapshot)

    graph_path, saved_graph = find_graph(
        commit, len(sources)
    )

    # STEP 38 결과를 그대로 신뢰하지 않고 원본 AST로 재검사
    fresh_graph = analyze_sources(sources)

    for field in ("functions", "resolved_calls", "other_calls"):
        if saved_graph[field] != fresh_graph[field]:
            raise ValueError(
                f"STEP 38 graph mismatch: {field}"
            )

    entries = build_entries(sources, fresh_graph)

    if len(entries) != len(fresh_graph["resolved_calls"]):
        raise ValueError("Evidence coverage mismatch")

    report = {
        "step": 39,
        "commit": commit,
        "source_files": len(sources),
        "step37_manifest": str(step37.resolve()),
        "step38_report": str(graph_path.resolve()),
        "resolved_calls": len(fresh_graph["resolved_calls"]),
        "unresolved_calls": len(fresh_graph["other_calls"]),
        "entries": entries,
        "status": "success",
        "scope": "verified top-level direct calls only",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)

    run_id = "step39_" + uuid.uuid4().hex[:12]
    json_path = OUTPUT_ROOT / f"{run_id}.json"
    md_path = OUTPUT_ROOT / f"{run_id}.md"

    with json_path.open("x", encoding="utf-8") as file:
        json.dump(report, file, ensure_ascii=False, indent=2)

    with md_path.open("x", encoding="utf-8") as file:
        file.write(render_markdown(report))

    print("=== STEP 39 EVIDENCE EXPLANATION ===")
    print("COMMIT:", commit)
    print("SOURCE FILES:", len(sources))
    print("EXPLAINED DIRECT CALLS:", len(entries))
    print("UNRESOLVED CALLS:", report["unresolved_calls"])

    for entry in entries:
        if (
            entry["caller"].endswith(".run_agent_with_memory")
            and entry["target"].endswith(".run_agent")
        ):
            print()
            print("=== VERIFIED MEMORY -> CORE CONNECTION ===")
            print("CALLER:", entry["caller"])
            print("TARGET:", entry["target"])
            print("LINE:", entry["call_line"])
            print("SOURCE:")
            print(entry["code"])
            for key, value in entry["explanation"].items():
                print(key.upper() + ":", value)

    print()
    print("STATUS:", report["status"])
    print("MARKDOWN:", md_path.resolve())
    print("JSON:", json_path.resolve())
    print("SUCCESS: STEP 39 LIVE VERIFIED")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python -m app.agent.evidence_explainer SNAPSHOT")
        sys.exit(2)

    try:
        main(Path(sys.argv[1]))
    except Exception as error:
        print("STATUS: failed")
        print("ERROR:", error)
        sys.exit(1)
