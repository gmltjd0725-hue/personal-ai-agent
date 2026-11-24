import asyncio
import json
import re
import time
from datetime import datetime
from pathlib import Path

from app.agent import github_code_qa as qa

QUESTION = "Explain run_agent() in app/agent/core.py"
AST_START = "\n\n[AST STATIC SOURCE ANALYSIS]\n"
AST_END = "only when supported by the source code."

original_explain = qa.explain_code
captured = {}
timings = {}


async def measured_a(question, evidence):
    captured["question"] = question
    captured["evidence"] = evidence
    started = time.perf_counter()
    try:
        answer = await original_explain(question, evidence)
        captured["answer_a"] = answer
        return answer
    finally:
        timings["A_seconds"] = round(
            time.perf_counter() - started, 3
        )


def confirm(*args):
    print("Read-only GitHub analysis requested.")
    try:
        return input("Approve? [y/N]: ").strip().lower() == "y"
    except (EOFError, KeyboardInterrupt):
        return False


def make_b(question):
    if "[SOURCE-DERIVED CODE FACTS]" not in question:
        raise ValueError("Required source facts not found")

    if question.count(AST_START) != 1:
        raise ValueError("Unexpected AST section count")

    before, remaining = question.split(AST_START, 1)

    if AST_END not in remaining:
        raise ValueError("AST boundary not found")

    _, after = remaining.split(AST_END, 1)
    candidate = before.rstrip() + after

    if len(candidate) >= len(question):
        raise ValueError("Candidate is not shorter")

    return candidate


def citations(answer, evidence):
    found = set(re.findall(r"\[(\d+)\]", answer))
    valid = {str(item["id"]) for item in evidence}

    return {
        "citations": sorted(found),
        "invalid_citations": sorted(found - valid),
        "citation_missing": not bool(found),
    }


async def main():
    qa.explain_code = measured_a

    try:
        result = await qa.run_question(QUESTION, confirm)
    finally:
        qa.explain_code = original_explain

    if "question" not in captured or "answer_a" not in captured:
        print("STOP: Baseline model request was not completed.")
        print("STATUS:", result.get("status"))
        return

    question_a = captured["question"]
    evidence = captured["evidence"]

    try:
        question_b = make_b(question_a)
        question_b += (
            "\n\n[FINAL ANSWER REQUIREMENTS]\n"
            "Write the entire explanation in Korean (Hangul). "
            "English is allowed only for code identifiers and API names. "
            "Cite the actual provided evidence IDs such as [1] and [2] "
            "immediately after statements supported by source code. "
            "Use only evidence IDs that occur in the supplied snippets. "
            "Never fabricate citations or runtime results. "
            "If a statement lacks evidence, explicitly say "
            "that it is not verified. "
            "Distinguish conditional branches from unconditional behavior. "
        )
    except ValueError as exc:
        print("STOP: B prompt cannot be safely constructed.")
        print("REASON:", exc)
        return

    started = time.perf_counter()
    answer_b = await original_explain(question_b, evidence)
    timings["B_seconds"] = round(
        time.perf_counter() - started, 3
    )

    time_delta = round(
        timings["A_seconds"] - timings["B_seconds"], 3
    )

    report = {
        "experiment": "AST summary removal",
        "same_evidence": True,
        "evidence_items": len(evidence),
        "A_prompt_chars": len(question_a),
        "B_prompt_chars": len(question_b),
        "prompt_chars_saved": len(question_a) - len(question_b),
        "A_seconds": timings["A_seconds"],
        "B_seconds": timings["B_seconds"],
        "time_saved_seconds": time_delta,
        "A_citations": citations(captured["answer_a"], evidence),
        "B_citations": citations(answer_b, evidence),
        "baseline_status": result.get("status"),
        "baseline_review_status": result.get(
            "answer_review_status"
        ),
        "decision": "MANUAL_REVIEW_REQUIRED",
    }

    korean_chars = sum(
        "\\uac00" <= ch <= "\\ud7a3" for ch in answer_b
    )

    b_citation_check = citations(answer_b, evidence)

    report["experiment"] = (
        "AST summary removal plus Korean citation guidance"
    )
    report["B2_checks"] = {
        "korean_character_count": korean_chars,
        "korean_output_heuristic_pass": korean_chars >= 20,
        "citation_present": not b_citation_check["citation_missing"],
        "valid_citation_ids_only": not bool(
            b_citation_check["invalid_citations"]
        ),
        "semantic_accuracy_verified": False,
    }

    report["decision"] = "MANUAL_REVIEW_REQUIRED"

    folder = Path("perf_reports")
    folder.mkdir(exist_ok=True)

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    report_path = folder / ("prompt_ab_" + stamp + ".json")
    answers_path = folder / ("prompt_ab_answers_" + stamp + ".txt")

    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    answers_path.write_text(
        "=== A ANSWER ===\n"
        + captured["answer_a"]
        + "\n\n=== B ANSWER ===\n"
        + answer_b,
        encoding="utf-8",
    )

    print("\n=== A/B COMPARISON ===")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("REPORT:", report_path)
    print("ANSWERS:", answers_path)
    print("ORIGINAL AGENT FILES: UNCHANGED")


if __name__ == "__main__":
    asyncio.run(main())
