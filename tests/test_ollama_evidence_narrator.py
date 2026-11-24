import unittest

from app.agent.ollama_evidence_narrator import (
    build_messages,
    call_ollama,
    check_draft,
)


class Step41Tests(unittest.TestCase):

    def setUp(self):
        self.facts = {
            "F1": "memory.py:66 run_agent(message)",
            "F2": "core.py:70 async def run_agent(message)",
        }

    def test_prompt_contains_facts(self):
        messages = build_messages(
            "두 함수 연결 설명", self.facts
        )
        self.assertIn(
            "memory.py:66",
            messages[1]["content"]
        )

    def test_prompt_requires_no_guessing(self):
        messages = build_messages(
            "연결 설명", self.facts
        )
        self.assertIn(
            "추측하지 마세요",
            messages[0]["content"]
        )

    def test_mock_model_response(self):
        def fake_model(messages):
            return "memory 함수가 run_agent를 호출합니다. [F1]"

        answer = call_ollama(
            build_messages("연결", self.facts),
            transport=fake_model
        )
        self.assertIn("[F1]", answer)

    def test_valid_citation_format(self):
        result = check_draft(
            "코드에서 직접 호출합니다. [F1]",
            self.facts
        )
        self.assertTrue(result["format_valid"])

    def test_missing_citation(self):
        result = check_draft(
            "출처 없는 설명입니다.",
            self.facts
        )
        self.assertFalse(result["format_valid"])

    def test_invalid_citation(self):
        result = check_draft(
            "확인되지 않은 근거입니다. [F99]",
            self.facts
        )
        self.assertFalse(result["format_valid"])

    def test_empty_answer(self):
        result = check_draft("", self.facts)
        self.assertFalse(result["format_valid"])

    def test_semantic_verification_not_claimed(self):
        result = check_draft(
            "설명입니다. [F1]", self.facts
        )
        self.assertFalse(
            result["semantic_correctness_proven"]
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
