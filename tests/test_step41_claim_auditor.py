import unittest

from app.agent.step41_claim_auditor import (
    audit_draft,
    classify_claim,
    split_claims,
)


FACTS = {
    "F1": "memory_agent.py:66 run_agent(user_message)",
    "F2": "core.py:70 def run_agent(user_message)",
    "F3": "is_memory_question false branch",
    "F4": "result receives return value",
    "F5": "save_task call",
    "F6": "return statements",
}


class Step41ATests(unittest.TestCase):

    def test_split_claims(self):
        items = split_claims(
            "첫 문장 [F1]\n\n둘째 문장 [F2]"
        )

        self.assertEqual(len(items), 2)
        self.assertEqual(
            items[0]["citation_ids"], ["F1"]
        )

    def test_missing_citation(self):
        status, issues = classify_claim(
            "근거 없이 작성한 설명",
            [],
            FACTS,
        )

        self.assertEqual(status, "needs_review")
        self.assertTrue(issues)

    def test_unknown_citation(self):
        status, issues = classify_claim(
            "없는 근거를 인용합니다. [F99]",
            ["F99"],
            FACTS,
        )

        self.assertEqual(
            status, "contradiction_or_invalid"
        )

    def test_exclusive_condition_detected(self):
        status, issues = classify_claim(
            "run_agent 함수는 조건이 거짓인 "
            "경우에만 실행됩니다. [F3]",
            ["F3"],
            FACTS,
        )

        self.assertEqual(
            status, "contradiction_or_invalid"
        )

    def test_reverse_call_detected(self):
        status, issues = classify_claim(
            "run_agent 함수가 "
            "run_agent_with_memory 함수를 호출합니다. [F1]",
            ["F1"],
            FACTS,
        )

        self.assertEqual(
            status, "contradiction_or_invalid"
        )

    def test_valid_id_not_semantic_proof(self):
        status, issues = classify_claim(
            "AI가 모든 오류를 자동 수정합니다. [F1]",
            ["F1"],
            FACTS,
        )

        self.assertEqual(status, "needs_review")

    def test_multiple_claims_audit(self):
        report = audit_draft(
            "run_agent 함수는 거짓인 경우에만 실행됩니다. [F3]\n"
            "호출 결과를 result에 저장합니다. [F4]",
            FACTS,
        )

        self.assertEqual(report["claims_total"], 2)
        self.assertEqual(
            report["contradictions_or_invalid"], 1
        )
        self.assertFalse(
            report["semantic_correctness_proven"]
        )

    def test_empty_draft(self):
        report = audit_draft("", FACTS)
        self.assertEqual(
            report["review_status"], "invalid_input"
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
