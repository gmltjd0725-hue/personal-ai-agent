import unittest

from app.agent.claim_evidence_bridge import (
    assess_draft,
    verified_structural_facts,
)
from app.agent.structured_fact_verifier import (
    build_facts,
)


FACTS = {
    "F1": "직접 호출 근거",
    "F2": "함수 정의",
    "F3": "조건 분기",
    "F4": "인자와 결과 대입",
    "F5": "save_task 코드",
    "F6": "return 코드",
}


class Step41A3Tests(unittest.TestCase):

    def test_structural_facts(self):
        sources = {
            "app/agent/core.py": (
                b"def run_agent(message):\n"
                b"    return message\n"
            ),
            "app/agent/memory_agent.py": (
                b"from app.agent.core import run_agent\n"
                b"def run_agent_with_memory(message):\n"
                b"    if flag:\n"
                b"        return None\n"
                b"    else:\n"
                b"        result = run_agent(message)\n"
                b"    return result\n"
            ),
        }

        facts = build_facts(sources)["facts"]
        output = verified_structural_facts(facts)

        self.assertEqual(len(output), 3)
        self.assertTrue(all(
            x["verification"] == "verified_structural"
            for x in output
        ))

    def test_overgeneralization_flagged(self):
        draft = (
            "[F3] run_agent 함수는 조건이 거짓인 "
            "경우에만 실행됩니다."
        )

        result = assess_draft(draft, FACTS)
        self.assertEqual(result["flagged"], 1)

    def test_wrong_f5_topic(self):
        result = assess_draft(
            "[F5] 결과는 다른 함수로 반환됩니다.",
            FACTS,
        )

        self.assertEqual(
            result["review_required"], 1
        )
        self.assertIn(
            "save_task",
            result["claims"][0]["issues"][0]
        )

    def test_f5_mention_not_proof(self):
        result = assess_draft(
            "[F5] save_task가 모든 데이터를 "
            "항상 정확히 저장합니다.",
            FACTS,
        )

        self.assertEqual(
            result["ai_claims_verified"], 0
        )
        self.assertEqual(
            result["unverified"], 1
        )

    def test_unknown_reference(self):
        result = assess_draft(
            "[F99] 없는 근거입니다.",
            FACTS,
        )
        self.assertEqual(result["flagged"], 1)

    def test_no_citation(self):
        result = assess_draft(
            "근거 없는 설명입니다.",
            FACTS,
        )
        self.assertEqual(
            result["review_required"], 1
        )

    def test_f6_topic_warning(self):
        result = assess_draft(
            "[F6] 네트워크 속도가 빨라집니다.",
            FACTS,
        )

        self.assertEqual(
            result["review_required"], 1
        )

    def test_no_semantic_proof(self):
        result = assess_draft(
            "[F1] 함수 호출이 존재합니다.",
            FACTS,
        )
        self.assertFalse(
            result["semantic_correctness_proven"]
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
