import ast
import json
import sys
import uuid
from pathlib import Path

from app.agent.static_call_graph import (
    analyze_sources,
    load_verified_sources,
)
from app.agent.evidence_explainer import (
    OUTPUT_ROOT as EXPLANATION_ROOT,
    build_entries,
    render_markdown,
)


OUTPUT_ROOT = Path("data/evidence_audits")


def audit(sources, commit, report, markdown):
    errors = []
    notes = []

    def fail(message):
        errors.append(message)

    fresh = analyze_sources(sources)
    expected = build_entries(sources, fresh)
    actual = report.get("entries", [])

    if report.get("commit") != commit:
        fail("GitHub 커밋 불일치")

    if report.get("source_files") != len(sources):
        fail("원본 파일 개수 불일치")

    if report.get("resolved_calls") != len(
        fresh["resolved_calls"]
    ):
        fail("직접 호출 개수 불일치")

    if report.get("unresolved_calls") != len(
        fresh["other_calls"]
    ):
        fail("미해석 호출 개수 불일치")

    if report.get("status") != "success":
        fail("39단계 보고서 상태가 success가 아님")

    if not isinstance(actual, list):
        fail("설명 항목 목록이 아님")
        actual = []

    if len(actual) != len(expected):
        fail(
            "설명 개수 불일치: "
            f"기대 {len(expected)}, 실제 {len(actual)}"
        )

    # 순서에 의존하지 않고 항목별 근거를 비교한다.
    def identity(entry):
        return (
            entry["caller_file"],
            entry["call_line"],
            entry["caller"],
            entry["target"],
        )

    expected_map = {}
    actual_map = {}

    for entry in expected:
        key = identity(entry)
        if key in expected_map:
            fail(f"원본 호출 식별자 중복: {key}")
        expected_map[key] = entry

    for index, entry in enumerate(actual):
        try:
            key = identity(entry)
        except (KeyError, TypeError):
            fail(f"설명 {index + 1}: 식별 정보 손상")
            continue

        if key in actual_map:
            fail(f"설명 호출 식별자 중복: {key}")
        actual_map[key] = entry

    missing = set(expected_map) - set(actual_map)
    extra = set(actual_map) - set(expected_map)

    for key in sorted(missing):
        fail(f"설명 누락: {key}")

    for key in sorted(extra):
        fail(f"원본에서 확인되지 않은 설명: {key}")

    fields = (
        "caller",
        "target",
        "caller_file",
        "target_file",
        "definition_line",
        "call_line",
        "code",
        "explanation",
        "later_variable_use_lines",
        "verification",
    )

    for key in sorted(set(expected_map) & set(actual_map)):
        original = expected_map[key]
        supplied = actual_map[key]

        for field in fields:
            if supplied.get(field) != original.get(field):
                fail(
                    f"{key}: {field} 내용 불일치"
                )

        # 원본 AST에서 직접 호출이 존재하는지도 재확인.
        source = sources[original["caller_file"]]
        tree = ast.parse(source.decode("utf-8-sig"))

        found = any(
            isinstance(node, ast.Call)
            and node.lineno == original["call_line"]
            and ast.unparse(node.func)
            == next(
                (
                    call["expression"]
                    for call in fresh["resolved_calls"]
                    if (
                        call["caller_file"],
                        call["call_line"],
                        call["caller"],
                        call["target"],
                    ) == key
                ),
                None
            )
            for node in ast.walk(tree)
        )

        if not found:
            fail(f"{key}: 실제 AST 호출을 찾지 못함")

    # JSON 보고서에서 생성되는 Markdown 원문 검사
    try:
        rendered = render_markdown(report)
        if markdown != rendered:
            fail("Markdown 내용이 JSON 보고서와 일치하지 않음")
    except Exception as error:
        fail(f"Markdown 재생성 실패: {error}")

    notes.append(
        "본 검사는 원본 코드·호출 관계·보고서의 "
        "구조적 일치 여부를 확인합니다."
    )
    notes.append(
        "설명의 자연어 의미, 실제 실행 성공, "
        "모든 동적 호출까지 검증하는 것은 아닙니다."
    )
    notes.append(
        "검증 대상은 38단계에서 해석된 최상위 함수 "
        "간 직접 호출입니다. 전체 코드 설명 범위는 아닙니다."
    )

    return {
        "status": "success" if not errors else "failed",
        "source_files": len(sources),
        "expected_explanations": len(expected),
        "actual_explanations": len(actual),
        "missing_explanations": len(missing),
        "extra_explanations": len(extra),
        "unresolved_or_external_calls": len(
            fresh["other_calls"]
        ),
        "structural_checks_passed": len(errors) == 0,
        "semantic_correctness_proven": False,
        "errors": errors,
        "notes": notes,
    }


def latest_report(commit, source_count):
    candidates = []

    for path in EXPLANATION_ROOT.glob("step39_*.json"):
        data = json.loads(
            path.read_text(encoding="utf-8")
        )

        if (
            data.get("commit") == commit
            and data.get("source_files") == source_count
        ):
            candidates.append((path, data))

    if not candidates:
        raise ValueError(
            "일치하는 39단계 보고서가 없습니다."
        )

    candidates.sort(
        key=lambda item: item[0].stat().st_mtime
    )

    return candidates[-1]


def main(snapshot):
    sources, commit, step37 = load_verified_sources(
        snapshot
    )

    report_path, report = latest_report(
        commit, len(sources)
    )

    # 동일 이름의 Markdown 결과를 조회한다.
    markdown_path = report_path.with_suffix(".md")

    if not markdown_path.is_file():
        raise ValueError(
            "39단계 Markdown 파일이 없습니다."
        )

    markdown = markdown_path.read_text(
        encoding="utf-8"
    )

    result = audit(
        sources,
        commit,
        report,
        markdown
    )

    # 보고서의 출처도 현재 검증된 스냅샷과 일치해야 함.
    if report.get("step37_manifest") != str(
        step37.resolve()
    ):
        result["errors"].append(
            "39단계에서 사용한 37단계 출처 불일치"
        )
        result["status"] = "failed"
        result["structural_checks_passed"] = False

    result["step"] = 40
    result["source_commit"] = commit
    result["step39_report"] = str(
        report_path.resolve()
    )

    OUTPUT_ROOT.mkdir(
        parents=True,
        exist_ok=True
    )

    output = OUTPUT_ROOT / (
        "step40_" + uuid.uuid4().hex[:12] + ".json"
    )

    with output.open("x", encoding="utf-8") as file:
        json.dump(
            result,
            file,
            ensure_ascii=False,
            indent=2
        )

    print("=== STEP 40 EVIDENCE AUDIT ===")
    print("COMMIT:", commit)
    print("SOURCE FILES:", result["source_files"])
    print(
        "EXPECTED EXPLANATIONS:",
        result["expected_explanations"]
    )
    print(
        "ACTUAL EXPLANATIONS:",
        result["actual_explanations"]
    )
    print(
        "MISSING EXPLANATIONS:",
        result["missing_explanations"]
    )
    print(
        "EXTRA EXPLANATIONS:",
        result["extra_explanations"]
    )
    print(
        "UNRESOLVED CALLS:",
        result["unresolved_or_external_calls"]
    )

    for error in result["errors"]:
        print("ERROR:", error)

    print(
        "SEMANTIC CORRECTNESS PROVEN:",
        result["semantic_correctness_proven"]
    )
    print("STATUS:", result["status"])
    print("REPORT:", output.resolve())

    if result["status"] != "success":
        return 1

    print("SUCCESS: STEP 40 STRUCTURAL AUDIT VERIFIED")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(
            "Usage: python -m "
            "app.agent.evidence_auditor SNAPSHOT"
        )
        sys.exit(2)

    try:
        sys.exit(main(Path(sys.argv[1])))
    except Exception as error:
        print("STATUS: failed")
        print("ERROR:", error)
        sys.exit(1)
