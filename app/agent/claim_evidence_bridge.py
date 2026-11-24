import json
import re
import sys
import uuid
from pathlib import Path

from app.agent.ollama_evidence_narrator import (
    verified_input,
    find_connection,
    evidence_facts,
)
from app.agent.step41_claim_auditor import (
    audit_draft,
    latest_step41_report,
)
from app.agent.structured_fact_verifier import (
    build_facts,
    target_example,
    verify_claim,
)


OUTPUT_ROOT = Path("data/claim_evidence_bridge")


def verified_structural_facts(facts):
    reference = target_example(facts)

    claim = {
        "caller_file": reference["caller_file"],
        "call_line": reference["call_line"],
        "caller": reference["caller"],
        "target": reference["target"],
        "arguments": reference["arguments"],
        "received_in": reference["received_in"],
        "conditional_context": reference["conditional_context"],
    }

    verification = verify_claim(claim, facts)

    if verification["status"] != "verified_structural":
        raise ValueError("AST 구조적 사실 재검증 실패")

    caller_name = reference["caller"].split(".")[-1]
    target_name = reference["target"].split(".")[-1]

    args = ", ".join(reference["arguments"])
    receiver = reference["received_in"]

    location = (
        f"{reference['caller_file']}:"
        f"{reference['call_line']}"
    )

    branch = reference["conditional_context"]

    if branch:
        conditions = "; ".join(
            f"{item['line']}줄의 "
            f"`{item['condition']}` "
            f"{item['branch']} 분기"
            for item in branch
        )
    else:
        conditions = "기록된 if 분기 조건 없음"

    # 아래 문장은 AI가 생성하지 않는다.
    # 재검증된 AST 필드에서만 구성한다.
    return [
        {
            "fact_id": reference["fact_id"],
            "source": location,
            "statement": (
                f"`{caller_name}()` 함수 내부에 "
                f"`{target_name}({args})` 호출식이 존재합니다."
            ),
            "verification": "verified_structural",
        },
        {
            "fact_id": reference["fact_id"],
            "source": location,
            "statement": (
                f"호출식이 포함된 대입 구문의 "
                f"대상은 `{receiver}`입니다."
                if receiver
                else "호출 결과의 대입 대상은 확인되지 않았습니다."
            ),
            "verification": "verified_structural",
        },
        {
            "fact_id": reference["fact_id"],
            "source": location,
            "statement": (
                f"해당 호출이 속한 정적 분기: {conditions}."
            ),
            "verification": "verified_structural",
        },
    ]


def assess_draft(answer, evidence):
    baseline = audit_draft(answer, evidence)
    results = []

    for claim in baseline["claims"]:
        text = claim["text"]
        references = claim["citation_ids"]
        issues = list(claim["issues"])

        # 근거 번호가 존재하더라도 해당 근거의
        # 핵심 주제를 설명했는지는 별도 확인한다.
        if "F5" in references:
            if not re.search(
                r"save_task|task_id|작업.{0,8}저장",
                text,
                flags=re.IGNORECASE,
            ):
                issues.append(
                    "F5는 save_task 호출 코드인데 "
                    "설명에서 저장 동작을 확인하기 어려움"
                )

        if "F6" in references:
            if not re.search(
                r"return|반환|response|tool_used|tool_result",
                text,
                flags=re.IGNORECASE,
            ):
                issues.append(
                    "F6는 return 구문인데 반환 구조 설명이 부족함"
                )

        if claim["status"] == "contradiction_or_invalid":
            status = "flagged"
        elif issues:
            status = "review_required"
        else:
            status = "unverified"

        results.append({
            "index": claim["index"],
            "text": text,
            "citation_ids": references,
            "status": status,
            "issues": issues,
        })

    return {
        "total": len(results),
        "flagged": sum(
            c["status"] == "flagged"
            for c in results
        ),
        "review_required": sum(
            c["status"] == "review_required"
            for c in results
        ),
        "unverified": sum(
            c["status"] == "unverified"
            for c in results
        ),
        "ai_claims_verified": 0,
        "claims": results,
        "semantic_correctness_proven": False,
    }


def render_markdown(report):
    lines = [
        "# STEP 41-A-3 — 근거 연결 검토",
        "",
        f"GitHub commit: `{report['commit']}`",
        "",
        "## 1. AST로 확인된 구조적 사실",
        "",
        "이 영역은 원본 AST 분석에서 직접 구성한 설명입니다.",
        "",
    ]

    for fact in report["structural_facts"]:
        lines.extend([
            f"- **{fact['source']}** — {fact['statement']}",
        ])

    lines.extend([
        "",
        "## 2. AI 자연어 설명 검토",
        "",
        "다음 항목은 자동 생성 초안이며, "
        "정확성이 확인된 설명으로 승인하지 않습니다.",
        "",
    ])

    for claim in report["draft_audit"]["claims"]:
        lines.extend([
            f"### 주장 {claim['index']}",
            "",
            f"상태: `{claim['status']}`",
            "",
            claim["text"],
            "",
        ])

        for issue in claim["issues"]:
            lines.append(f"- 검토 사유: {issue}")

        lines.append("")

    lines.extend([
        "## 3. 검증 범위",
        "",
        "- 구조적 사실은 정적 AST 분석에 한정됩니다.",
        "- AI 자연어 설명의 전체 의미는 검증되지 않았습니다.",
        "- F5/F6 주제 검사는 검토 신호이지 의미 판정이 아닙니다.",
        "- 실제 실행 성공과 외부 시스템 동작은 검증하지 않습니다.",
        "",
    ])

    return "\n".join(lines)


def run(snapshot):
    sources, commit, step39 = verified_input(snapshot)

    connection = find_connection(step39)
    evidence = evidence_facts(sources, connection)

    analysis = build_facts(sources)
    structural = verified_structural_facts(
        analysis["facts"]
    )

    previous_path, previous = latest_step41_report(
        commit
    )

    if previous.get("verified_facts") != evidence:
        raise ValueError(
            "STEP 41 원본 근거 불일치"
        )

    draft = previous.get("ai_explanation_draft")

    if not isinstance(draft, str):
        raise ValueError("AI 설명 형식 오류")

    audit = assess_draft(draft, evidence)

    report = {
        "step": "41-A-3",
        "commit": commit,
        "source_files": len(sources),
        "step41_report": str(
            previous_path.resolve()
        ),
        "structural_facts": structural,
        "draft_audit": audit,
        "status": "audit_completed",
        "meaning": (
            "검사 수행 완료. "
            "AI 설명의 의미적 정확성은 미확인."
        ),
    }

    OUTPUT_ROOT.mkdir(
        parents=True,
        exist_ok=True
    )

    name = "step41a3_" + uuid.uuid4().hex[:12]
    json_path = OUTPUT_ROOT / (name + ".json")
    md_path = OUTPUT_ROOT / (name + ".md")

    with json_path.open("x", encoding="utf-8") as file:
        json.dump(
            report,
            file,
            ensure_ascii=False,
            indent=2,
        )

    md_path.write_text(
        render_markdown(report),
        encoding="utf-8",
    )

    print("=== STEP 41-A-3 EVIDENCE BRIDGE ===")
    print("COMMIT:", commit)
    print("SOURCE FILES:", len(sources))
    print("AST FACTS:", len(structural))
    print("AI CLAIMS:", audit["total"])
    print("FLAGGED:", audit["flagged"])
    print("REVIEW REQUIRED:", audit["review_required"])
    print("UNVERIFIED:", audit["unverified"])
    print("AI CLAIMS VERIFIED:", audit["ai_claims_verified"])
    print("SEMANTIC CORRECTNESS PROVEN: False")

    for claim in audit["claims"]:
        print()
        print("CLAIM:", claim["index"])
        print("STATUS:", claim["status"])
        for issue in claim["issues"]:
            print("ISSUE:", issue)

    print()
    print("STATUS:", report["status"])
    print("MARKDOWN:", md_path.resolve())
    print("JSON:", json_path.resolve())
    print("SUCCESS: STEP 41-A-3 AUDIT COMPLETED")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(
            "Usage: python -m "
            "app.agent.claim_evidence_bridge SNAPSHOT"
        )
        sys.exit(2)

    try:
        sys.exit(run(Path(sys.argv[1])))
    except Exception as error:
        print("STATUS: failed")
        print("ERROR:", error)
        sys.exit(1)
