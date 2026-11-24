import unittest

from app.agent.evidence_based_rewriter import (
    inspect_evidence,
    make_explanations,
    revise_draft,
)
from app.agent.explanation_deduplicator import (
    audit_duplicates,
)


class EvidenceRewriteTests(unittest.TestCase):

    def setUp(self):
        core = (
            b"def run_agent():\n"
            b"    if True:\n"
            b"        return {'response': 'a', "
            b"'tool_used': None, 'tool_result': None}\n"
            b"    return {'response': 'b', "
            b"'tool_used': 'x', 'tool_result': 1}\n"
        )

        memory = (
            b"def run_agent_with_memory(user_message):\n"
            b"    task_id = save_task(\n"
            b"        user_message=user_message,\n"
            b"        agent_response=result['response'],\n"
            b"        tool_used=result['tool_used'],\n"
            b"        tool_result=result['tool_result'],\n"
            b"    )\n"
        )

        self.evidence = inspect_evidence(core, memory)

    def test_save_task_evidence(self):
        self.assertEqual(
            self.evidence["F5"]["keywords"]["user_message"],
            "user_message"
        )

    def test_return_evidence(self):
        self.assertEqual(
            len(self.evidence["F6"]["returns"]), 2
        )

    def test_different_explanations(self):
        descriptions = make_explanations(self.evidence)
        self.assertIn("save_task", descriptions["F5"])
        self.assertIn("tool_used", descriptions["F6"])

        result = audit_duplicates(
            descriptions["F5"] + "\n" + descriptions["F6"]
        )
        self.assertEqual(
            len(result["exact_duplicate_pairs"]), 0
        )

    def test_preserve_other_claims(self):
        replacements = make_explanations(self.evidence)
        text = (
            "[F1] 기존 설명\n"
            "[F5] 이전 저장 설명\n"
            "[F6] 이전 반환 설명"
        )

        result = revise_draft(text, replacements)
        self.assertIn("[F1] 기존 설명", result)
        self.assertNotIn("이전 저장 설명", result)

    def test_missing_evidence_rejected(self):
        with self.assertRaises(ValueError):
            revise_draft(
                "[F5] 저장 설명",
                make_explanations(self.evidence)
            )

    def test_invalid_return_rejected(self):
        core = b"def run_agent():\n    return 1\n"
        memory = (
            b"def run_agent_with_memory(x):\n"
            b"    save_task(user_message=x, "
            b"agent_response=x, tool_used=x, "
            b"tool_result=x)\n"
        )

        with self.assertRaises(ValueError):
            inspect_evidence(core, memory)


if __name__ == "__main__":
    unittest.main(verbosity=2)
