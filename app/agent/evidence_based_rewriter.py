import ast
import json
import sys
import uuid
from pathlib import Path

from app.agent.static_call_graph import load_verified_sources
from app.agent.explanation_deduplicator import (
    audit_duplicates,
    extract_claims,
)


INPUT_ROOT = Path("data/ollama_explanations")
OUTPUT_ROOT = Path("data/revised_explanations")


def get_function(source, name):
    tree = ast.parse(source.decode("utf-8-sig"))

    matches = [
        node for node in tree.body
        if isinstance(node, (
            ast.FunctionDef,
            ast.AsyncFunctionDef
        ))
        and node.name == name
    ]

    if len(matches) != 1:
        raise ValueError("함수 정의 확인 실패: " + name)

    return matches[0]


def inspect_evidence(core_source, memory_source):
    core = get_function(core_source, "run_agent")
    memory = get_function(
        memory_source, "run_agent_with_memory"
    )

    save_calls = [
        node for node in ast.walk(memory)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "save_task"
    ]

    # ast.walk에는 중첩 함수도 포함될 수 있다.
    # 현재 기준 함수에 중첩 함수가 없다는 조건을 검사한다.
    nested = [
        node for node in ast.walk(memory)
        if node is not memory
        and isinstance(node, (
            ast.FunctionDef, ast.AsyncFunctionDef,
            ast.Lambda, ast.ClassDef
        ))
    ]

    if nested:
        raise ValueError(
            "중첩 스코프가 있어 자동 근거 추출을 중단함"
        )

    if len(save_calls) != 1:
        raise ValueError(
            "save_task 호출을 유일하게 확인하지 못함"
        )

    call = save_calls[0]
    keywords = {
        keyword.arg: ast.unparse(keyword.value)
        for keyword in call.keywords
        if keyword.arg is not None
    }

    expected = {
        "user_message",
        "agent_response",
        "tool_used",
        "tool_result",
    }

    if not expected.issubset(keywords):
        raise ValueError(
            "save_task 인자가 예상 구조와 다름"
        )

    returns = [
        node for node in ast.walk(core)
        if isinstance(node, ast.Return)
        and isinstance(node.value, ast.Dict)
    ]

    required_keys = {
        "response", "tool_used", "tool_result"
    }

    matching_returns = []

    for node in returns:
        keys = [
            key.value
            for key in node.value.keys
            if isinstance(key, ast.Constant)
            and isinstance(key.value, str)
        ]

        if set(keys) == required_keys and len(keys) == 3:
            matching_returns.append({
                "line": node.lineno,
                "keys": keys,
                "values": [
                    ast.unparse(value)
                    for value in node.value.values
                ],
            })

    if len(matching_returns) != 2:
        raise ValueError(
            "run_agent 반환 구조가 기존 근거와 다름"
        )

    return {
        "F5": {
            "file": "app/agent/memory_agent.py",
            "line": call.lineno,
            "keywords": keywords,
            "verified_type": "ast_call_structure",
        },
        "F6": {
            "file": "app/agent/core.py",
            "returns": matching_returns,
            "verified_type": "ast_return_structure",
        },
    }


def make_explanations(evidence):
    save = evidence["F5"]
    returns = evidence["F6"]["returns"]

    names = ", ".join(
        "`" + name + "`"
        for name in save["keywords"]
    )

    return {
        "F5": (
            "[F5] `run_agent_with_memory()` 내부의 "
            f"{save['line']}줄에서 `save_task()`를 호출하며, "
            f"{names} 인자를 전달하도록 작성되어 있습니다. "
            "이는 작업 기록 함수의 호출 구조를 보여주며, "
            "실제 저장 성공을 증명하지는 않습니다."
        ),
        "F6": (
            "[F6] `run_agent()`에는 "
            + ", ".join(
                str(item["line"]) + "줄"
                for item in returns
            )
            + "의 딕셔너리 반환문이 있습니다. "
            "각 반환문에는 `response`, `tool_used`, "
            "`tool_result` 키가 존재합니다. "
            "두 반환 경로에서 설정하는 값은 서로 다를 수 "
            "있으며, 실제 실행 결과는 검증되지 않았습니다."
        ),
    }


def revise_draft(original, replacements):
    claims = extract_claims(original)

    result = []
    counts = {"F5": 0, "F6": 0}

    for claim in claims:
        citations = claim["citations"]

        if len(citations) == 1 and citations[0][1:-1] in counts:
            key = citations[0][1:-1]
            counts[key] += 1
            result.append(replacements[key])
        else:
            result.append(claim["text"])

    if counts != {"F5": 1, "F6": 1}:
        raise ValueError(
            "F5/F6 원문을 각각 1개씩 식별하지 못함"
        )

    return "\n".join(result)


def load_original():
    paths = sorted(
        INPUT_ROOT.glob("step41_*.json"),
        key=lambda p: p.stat().st_mtime
    )

    if not paths:
        raise ValueError("STEP 41 보고서 없음")

    path = paths[-1]
    report = json.loads(path.read_text(encoding="utf-8"))
    draft = report.get("ai_explanation_draft")

    if not isinstance(draft, str):
        raise ValueError("AI 설명 형식 불일치")

    return path, report, draft


def run(snapshot):
    sources, commit, _ = load_verified_sources(snapshot)

    evidence = inspect_evidence(
        sources["app/agent/core.py"],
        sources["app/agent/memory_agent.py"],
    )

    original_path, original_report, draft = load_original()

    if original_report.get("commit") != commit:
        raise ValueError(
            "원본 AI 설명과 소스코드 커밋 불일치"
        )

    replacements = make_explanations(evidence)
    revised = revise_draft(draft, replacements)

    before = audit_duplicates(draft)
    after = audit_duplicates(revised)

    report = {
        "step": "41-C-2",
        "commit": commit,
        "source_report": str(original_path.resolve()),
        "evidence": evidence,
        "original_draft": draft,
        "revised_draft": revised,
        "unchanged_claims": ["F1", "F2", "F3", "F4"],
        "rewritten_claims": ["F5", "F6"],
        "duplicate_audit_before": before,
        "duplicate_audit_after": after,
        "limitations": [
            "F5/F6 설명은 검증된 AST 구조에 한정됨",
            "F1~F4의 정확성은 검증되지 않음",
            "문장 전체의 의미적 정확성은 증명되지 않음",
            "저장·네트워크·도구 실행의 성공 여부는 미검증",
        ],
    }

    OUTPUT_ROOT.mkdir(
        parents=True, exist_ok=True
    )

    run_id = uuid.uuid4().hex[:12]
    json_path = OUTPUT_ROOT / f"step41c2_{run_id}.json"
    md_path = OUTPUT_ROOT / f"step41c2_{run_id}.md"

    with json_path.open("x", encoding="utf-8") as file:
        json.dump(
            report, file, ensure_ascii=False, indent=2
        )

    with md_path.open("x", encoding="utf-8") as file:
        file.write(
            "# STEP 41-C-2 개선 설명\n\n"
            "F5/F6는 AST 구조에 근거한 수정안입니다. "
            "F1~F4는 검증되지 않은 원문입니다.\n\n"
            + revised
            + "\n\n## 검증 한계\n\n"
            + "\n".join(
                "- " + item for item in report["limitations"]
            )
            + "\n"
        )

    print("=== STEP 41-C-2 REWRITE CHECK ===")
    print("COMMIT:", commit)
    print("REWRITTEN: F5, F6")
    print(
        "EXACT DUPLICATES BEFORE:",
        len(before["exact_duplicate_pairs"])
    )
    print(
        "SIMILAR PAIRS BEFORE:",
        len(before["similar_pairs_for_review"])
    )
    print(
        "EXACT DUPLICATES AFTER:",
        len(after["exact_duplicate_pairs"])
    )
    print(
        "SIMILAR PAIRS AFTER:",
        len(after["similar_pairs_for_review"])
    )
    print()
    print("=== REVISED F5/F6 ===")
    print(replacements["F5"])
    print(replacements["F6"])
    print()
    print("OTHER CLAIMS VERIFIED: False")
    print("SEMANTIC CORRECTNESS PROVEN: False")
    print("ORIGINAL REPORT MODIFIED: False")
    print("JSON:", json_path.resolve())
    print("MARKDOWN:", md_path.resolve())
    print("SUCCESS: STEP 41-C-2 REPORT CREATED")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Snapshot path required")

    try:
        run(Path(sys.argv[1]))
    except Exception as error:
        print("STATUS: failed")
        print("ERROR:", error)
        sys.exit(1)

