import json
import re
import sys
import uuid
from difflib import SequenceMatcher
from pathlib import Path


INPUT_ROOT = Path("data/ollama_explanations")
OUTPUT_ROOT = Path("data/duplicate_audits")

CITATION = re.compile(r"\[F\d+\]")


def normalize(text):
    text = CITATION.sub("", text)
    text = re.sub(r"\s+", "", text)
    return text.strip(".,!?。 ")


def extract_claims(answer):
    return [
        {
            "line": index,
            "text": line.strip(),
            "citations": CITATION.findall(line),
            "normalized": normalize(line),
        }
        for index, line in enumerate(answer.splitlines(), 1)
        if line.strip()
    ]


def audit_duplicates(answer, threshold=0.72):
    claims = extract_claims(answer)
    exact = []
    similar = []

    for i, left in enumerate(claims):
        for right in claims[i + 1:]:
            if not left["normalized"] or not right["normalized"]:
                continue

            ratio = SequenceMatcher(
                None,
                left["normalized"],
                right["normalized"],
            ).ratio()

            pair = {
                "first_line": left["line"],
                "second_line": right["line"],
                "first_text": left["text"],
                "second_text": right["text"],
                "first_citations": left["citations"],
                "second_citations": right["citations"],
                "similarity": round(ratio, 4),
            }

            if left["normalized"] == right["normalized"]:
                exact.append(pair)
            elif ratio >= threshold:
                similar.append(pair)

    return {
        "total_claims": len(claims),
        "exact_duplicate_pairs": exact,
        "similar_pairs_for_review": similar,
        "original_preserved": True,
        "automatic_deletion": False,
        "semantic_equivalence_proven": False,
    }


def load_latest():
    reports = sorted(
        INPUT_ROOT.glob("step41_*.json"),
        key=lambda path: path.stat().st_mtime,
    )

    if not reports:
        raise ValueError("STEP 41 JSON 보고서 없음")

    path = reports[-1]
    report = json.loads(path.read_text(encoding="utf-8"))

    if not isinstance(report.get("ai_explanation_draft"), str):
        raise ValueError("AI 설명 데이터 형식 오류")

    return path, report


def main():
    source_path, report = load_latest()
    result = audit_duplicates(report["ai_explanation_draft"])

    result["step"] = "41-C"
    result["source_report"] = str(source_path.resolve())
    result["source_commit"] = report.get("commit")
    result["status"] = "audit_completed"

    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    output = OUTPUT_ROOT / (
        "step41c_" + uuid.uuid4().hex[:12] + ".json"
    )

    with output.open("x", encoding="utf-8") as file:
        json.dump(result, file, ensure_ascii=False, indent=2)

    print("=== STEP 41-C DUPLICATE AUDIT ===")
    print("CLAIMS:", result["total_claims"])
    print("EXACT DUPLICATE PAIRS:",
          len(result["exact_duplicate_pairs"]))
    print("SIMILAR PAIRS FOR REVIEW:",
          len(result["similar_pairs_for_review"]))

    for pair in result["exact_duplicate_pairs"]:
        print()
        print("EXACT DUPLICATE:")
        print(" A:", pair["first_text"])
        print(" B:", pair["second_text"])

    for pair in result["similar_pairs_for_review"]:
        print()
        print("SIMILARITY:", pair["similarity"])
        print(" A:", pair["first_text"])
        print(" B:", pair["second_text"])
        print("REVIEW: 기술적 차이 확인 필요")

    print()
    print("ORIGINAL PRESERVED: True")
    print("AUTO DELETE: False")
    print("SEMANTIC EQUIVALENCE PROVEN: False")
    print("STATUS:", result["status"])
    print("REPORT:", output.resolve())
    print("SUCCESS: STEP 41-C AUDIT COMPLETE")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("STATUS: failed")
        print("ERROR:", error)
        sys.exit(1)
