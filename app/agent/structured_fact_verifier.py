import hashlib
import json
import sys
import uuid
from pathlib import Path

from app.agent.static_call_graph import (
    analyze_sources,
    load_verified_sources,
)


OUTPUT_ROOT = Path("data/structured_facts")

ALLOWED_FIELDS = {
    "caller",
    "target",
    "caller_file",
    "call_line",
    "target_file",
    "target_definition_line",
    "arguments",
    "keyword_arguments",
    "received_in",
    "conditional_context",
}


def build_facts(sources):
    graph = analyze_sources(sources)
    facts = []

    for call in graph["resolved_calls"]:
        data = {
            "caller": call["caller"],
            "target": call["target"],
            "caller_file": call["caller_file"],
            "call_line": call["call_line"],
            "target_file": call["target_file"],
            "target_definition_line": call["target_definition_line"],
            "arguments": call["arguments"],
            "keyword_arguments": call["keyword_arguments"],
            "received_in": call["received_in"],
            "conditional_context": call["conditional_context"],
        }

        canonical = json.dumps(
            data, ensure_ascii=False, sort_keys=True
        )

        data["fact_id"] = hashlib.sha256(
            canonical.encode("utf-8")
        ).hexdigest()[:16]

        data["verification"] = "static_ast"
        facts.append(data)

    return {
        "facts": facts,
        "resolved_calls": len(facts),
        "unresolved_or_external_calls": len(graph["other_calls"]),
        "indexed_functions": graph["functions"],
    }


def verify_claim(claim, facts):
    """
    claim은 자연어 문장이 아닌 구조화된 주장이다.

    caller_file 및 call_line으로 특정 호출 위치를 찾고,
    지정된 필드가 AST 분석 결과와 일치하는지 검사한다.
    """
    if not isinstance(claim, dict):
        return {
            "status": "unsupported",
            "reason": "주장의 데이터 형식이 올바르지 않음",
        }

    extra = set(claim) - ALLOWED_FIELDS

    if extra:
        return {
            "status": "unsupported",
            "reason": "지원하지 않는 검증 필드: "
                      + ", ".join(sorted(extra)),
        }

    if not {
        "caller_file",
        "call_line",
    }.issubset(claim):
        return {
            "status": "unsupported",
            "reason": "원본 파일과 호출 줄 번호가 필요함",
        }

    candidates = [
        fact for fact in facts
        if fact["caller_file"] == claim["caller_file"]
        and fact["call_line"] == claim["call_line"]
    ]

    if len(candidates) != 1:
        return {
            "status": "unsupported",
            "reason": (
                "해당 위치에서 호출을 유일하게 확인할 수 없음"
            ),
        }

    fact = candidates[0]

    mismatches = []

    for key, expected in claim.items():
        actual = fact[key]

        if actual != expected:
            mismatches.append({
                "field": key,
                "claimed": expected,
                "observed": actual,
            })

    return {
        "status": (
            "contradicted" if mismatches
            else "verified_structural"
        ),
        "fact_id": fact["fact_id"],
        "source": (
            f"{fact['caller_file']}:{fact['call_line']}"
        ),
        "mismatches": mismatches,
        "semantic_correctness_proven": False,
    }


def target_example(facts):
    matches = [
        fact for fact in facts
        if fact["caller"] ==
        "app.agent.memory_agent.run_agent_with_memory"
        and fact["target"] ==
        "app.agent.core.run_agent"
    ]

    if len(matches) != 1:
        raise ValueError(
            "기준 함수 연결을 유일하게 확인하지 못했습니다."
        )

    return matches[0]


def run(snapshot):
    sources, commit, step37 = load_verified_sources(
        snapshot
    )

    analysis = build_facts(sources)
    facts = analysis["facts"]
    reference = target_example(facts)

    correct_claim = {
        "caller_file": reference["caller_file"],
        "call_line": reference["call_line"],
        "caller": (
            "app.agent.memory_agent.run_agent_with_memory"
        ),
        "target": "app.agent.core.run_agent",
        "arguments": ["user_message"],
        "received_in": "result",
        "conditional_context": [
            {
                "line": 45,
                "condition": "is_memory_question",
                "branch": "false",
            }
        ],
    }

    reversed_claim = {
        **correct_claim,
        "caller": "app.agent.core.run_agent",
        "target": (
            "app.agent.memory_agent.run_agent_with_memory"
        ),
    }

    wrong_argument = {
        "caller_file": reference["caller_file"],
        "call_line": reference["call_line"],
        "arguments": ["wrong_message"],
    }

    evaluations = {
        "correct_call": verify_claim(
            correct_claim, facts
        ),
        "reversed_call": verify_claim(
            reversed_claim, facts
        ),
        "wrong_argument": verify_claim(
            wrong_argument, facts
        ),
    }

    required = {
        "correct_call": "verified_structural",
        "reversed_call": "contradicted",
        "wrong_argument": "contradicted",
    }

    passed = all(
        evaluations[name]["status"] == expected
        for name, expected in required.items()
    )

    report = {
        "step": "41-A-2",
        "source_commit": commit,
        "source_files": len(sources),
        "step37_manifest": str(step37.resolve()),
        "analysis": analysis,
        "reference_tests": evaluations,
        "status": "success" if passed else "failed",
        "limitations": [
            "AST로 확인된 최상위 함수의 직접 호출만 검증",
            "자연어 주장 전체의 의미는 검증하지 않음",
            "동적 호출 및 외부 함수 내부 동작은 미확인",
            "조건 분기는 구문상의 위치이며 실행 보장은 아님",
            "일부 AST 분석 제한 및 누락 가능성 존재",
        ],
    }

    OUTPUT_ROOT.mkdir(
        parents=True, exist_ok=True
    )

    output = OUTPUT_ROOT / (
        "step41a2_" + uuid.uuid4().hex[:12] + ".json"
    )

    with output.open("x", encoding="utf-8") as file:
        json.dump(
            report, file,
            ensure_ascii=False, indent=2
        )

    print("=== STEP 41-A-2 STRUCTURED FACTS ===")
    print("COMMIT:", commit)
    print("SOURCE FILES:", len(sources))
    print("INDEXED FUNCTIONS:", analysis["indexed_functions"])
    print("RESOLVED CALLS:", analysis["resolved_calls"])
    print(
        "UNRESOLVED CALLS:",
        analysis["unresolved_or_external_calls"]
    )

    print()
    print("=== REFERENCE VERIFICATION ===")

    for name, result in evaluations.items():
        print(name.upper() + ":", result["status"])

        for mismatch in result.get("mismatches", []):
            print(
                "  FIELD:", mismatch["field"],
                "| CLAIMED:", mismatch["claimed"],
                "| OBSERVED:", mismatch["observed"]
            )

    print()
    print("SEMANTIC CORRECTNESS PROVEN: False")
    print("STATUS:", report["status"])
    print("REPORT:", output.resolve())

    if not passed:
        return 1

    print("SUCCESS: STEP 41-A-2 VERIFIED")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(
            "Usage: python -m "
            "app.agent.structured_fact_verifier SNAPSHOT"
        )
        sys.exit(2)

    try:
        sys.exit(run(Path(sys.argv[1])))
    except Exception as error:
        print("STATUS: failed")
        print("ERROR:", error)
        sys.exit(1)
