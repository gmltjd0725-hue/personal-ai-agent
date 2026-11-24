import json
import re
import sys
import uuid
from pathlib import Path

from app.agent.ollama_evidence_narrator import (
    OUTPUT_ROOT as STEP41_ROOT,
    verified_input,
    find_connection,
    evidence_facts,
)


OUTPUT_ROOT = Path("data/claim_audits")

CITATION = re.compile(r"\[([A-Za-z]\d+)\]")


def split_claims(answer):
    claims = []

    for line in answer.splitlines():
        line = line.strip()

        if not line:
            continue

        # 항목 내 문장은 임의로 결합하지 않고,
        # 원문 단위와 참조 ID를 함께 보존한다.
        citations = CITATION.findall(line)

        claims.append({
            "text": line,
            "citation_ids": citations,
        })

    return claims


def classify_claim(text, citations, facts):
    problems = []
    valid = set(facts)
    used = set(citations)

    unknown = sorted(used - valid)

    if unknown:
        problems.append(
            "존재하지 않는 근거: " + ", ".join(unknown)
        )

    if not citations:
        problems.append("근거 ID 없음")

    normalized = re.sub(r"\s+", " ", text)

    # 이미 확인된 대표적인 잘못된 일반화:
    # memory_agent의 조건을 run_agent 전체의 실행 제약으로 확대.
    exclusive = (
        re.search(
            r"run_agent(?:\(\))?\s*함수는.{0,100}"
            r"(?:경우에만|때만|조건에서만).{0,80}"
            r"(?:실행|호출)",
            normalized,
        )
        or re.search(
            r"run_agent(?:\(\))?\s*함수는.{0,100}"
            r"(?:실행|호출).{0,60}"
            r"(?:경우에만|때만|조건에서만)",
            normalized,
        )
    )

    if exclusive:
        problems.append(
            "호출 위치의 조건을 함수 전체의 실행 조건으로 "
            "일반화한 표현"
        )

    # 알려진 직접 호출 관계가 반대로 서술된 경우.
    reverse = re.search(
        r"run_agent(?:\(\))?\s*"
        r"(?:함수)?(?:가|에서).{0,80}"
        r"run_agent_with_memory(?:\(\))?.{0,35}"
        r"(?:호출|실행)",
        normalized,
    )

    if reverse:
        problems.append("검증된 함수 호출 방향과 충돌")

    if unknown or exclusive or reverse:
        return "contradiction_or_invalid", problems

    if not citations:
        return "needs_review", problems

    # 일부 매우 구체적인 구조적 주장만 직접 검증한다.
    # 인용 ID가 유효하다는 사실만으로는 검증 완료로 처리하지 않음.
    direct_call = (
        "F1" in used
        and "run_agent_with_memory" in normalized
        and "run_agent" in normalized
        and (
            "호출" in normalized
            or "전달" in normalized
        )
        and (
            "에서" in normalized
            or "가 " in normalized
        )
    )

    # 이 경우에도 문자열 검사만으로 방향이 명확하지 않을 수
    # 있으므로 확정 대신 검토 대상으로 남긴다.
    if direct_call:
        problems.append(
            "호출 관계를 언급하지만 문장 의미는 별도 검토 필요"
        )

    return "needs_review", problems


def audit_draft(answer, facts):
    claims = split_claims(answer)

    results = []

    for index, claim in enumerate(claims, start=1):
        status, issues = classify_claim(
            claim["text"],
            claim["citation_ids"],
            facts,
        )

        results.append({
            "index": index,
            "text": claim["text"],
            "citation_ids": claim["citation_ids"],
            "status": status,
            "issues": issues,
        })

    contradictions = sum(
        item["status"] == "contradiction_or_invalid"
        for item in results
    )

    needs_review = sum(
        item["status"] == "needs_review"
        for item in results
    )

    return {
        "claims_total": len(results),
        "verified_claims": 0,
        "contradictions_or_invalid": contradictions,
        "needs_review": needs_review,
        "claims": results,
        "semantic_correctness_proven": False,
        "review_status": (
            "invalid_input" if not results
            else "issues_detected" if contradictions
            else "review_required"
        ),
    }


def latest_step41_report(commit):
    candidates = []

    for path in STEP41_ROOT.glob("step41_*.json"):
        data = json.loads(
            path.read_text(encoding="utf-8")
        )

        if data.get("commit") == commit:
            candidates.append((path, data))

    if not candidates:
        raise ValueError(
            "현재 커밋과 일치하는 STEP 41 보고서 없음"
        )

    candidates.sort(
        key=lambda item: item[0].stat().st_mtime
    )

    return candidates[-1]


def run(snapshot):
    sources, commit, step39 = verified_input(snapshot)

    entry = find_connection(step39)
    facts = evidence_facts(sources, entry)

    previous_path, previous = latest_step41_report(
        commit
    )

    # STEP 41의 근거 자체가 현재 검증된 원본에서
    # 생성한 내용과 일치하는지 재확인.
    if previous.get("verified_facts") != facts:
        raise ValueError(
            "STEP 41 근거와 현재 원본의 내용 불일치"
        )

    answer = previous.get(
        "ai_explanation_draft", ""
    )

    if not isinstance(answer, str):
        raise ValueError("AI 설명 자료 형식 오류")

    result = audit_draft(answer, facts)

    result.update({
        "step": "41-A",
        "source_commit": commit,
        "source_report": str(previous_path.resolve()),
        "source_files": len(sources),
        "scope": (
            "Known contradiction patterns and citation "
            "structure only; general semantic verification "
            "is not implemented."
        ),
    })

    OUTPUT_ROOT.mkdir(
        parents=True,
        exist_ok=True
    )

    output = OUTPUT_ROOT / (
        "step41a_" + uuid.uuid4().hex[:12] + ".json"
    )

    with output.open(
        "x", encoding="utf-8"
    ) as file:
        json.dump(
            result,
            file,
            ensure_ascii=False,
            indent=2,
        )

    print("=== STEP 41-A CLAIM AUDIT ===")
    print("COMMIT:", commit)
    print("SOURCE FILES:", len(sources))
    print("CLAIMS:", result["claims_total"])
    print(
        "FLAGGED ISSUES:",
        result["contradictions_or_invalid"]
    )
    print(
        "NEEDS REVIEW:",
        result["needs_review"]
    )
    print(
        "SEMANTIC CORRECTNESS PROVEN:",
        result["semantic_correctness_proven"]
    )

    for item in result["claims"]:
        print()
        print(f"[CLAIM {item['index']}]")
        print("STATUS:", item["status"])
        print("TEXT:", item["text"])

        for issue in item["issues"]:
            print("ISSUE:", issue)

    print()
    print("REVIEW STATUS:", result["review_status"])
    print("REPORT:", output.resolve())
    print("SUCCESS: STEP 41-A AUDIT EXECUTED")

    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(
            "Usage: python -m "
            "app.agent.step41_claim_auditor SNAPSHOT"
        )
        sys.exit(2)

    try:
        sys.exit(run(Path(sys.argv[1])))
    except Exception as error:
        print("STATUS: failed")
        print("ERROR:", error)
        sys.exit(1)
