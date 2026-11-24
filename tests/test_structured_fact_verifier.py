import unittest

from app.agent.structured_fact_verifier import (
    build_facts,
    verify_claim,
)


class StructuredFactTests(unittest.TestCase):

    def setUp(self):
        sources = {
            "app/core.py": (
                b"def run_agent(message):\n"
                b"    return message\n"
            ),
            "app/memory.py": (
                b"from app.core import run_agent\n"
                b"def wrapper(message, flag):\n"
                b"    if flag:\n"
                b"        result = run_agent(message)\n"
                b"    else:\n"
                b"        result = None\n"
                b"    return result\n"
            ),
        }

        self.result = build_facts(sources)
        self.fact = self.result["facts"][0]

    def test_direct_call_found(self):
        self.assertEqual(
            self.result["resolved_calls"], 1
        )

    def test_correct_target(self):
        self.assertEqual(
            self.fact["target"], "app.core.run_agent"
        )

    def test_correct_claim_verified(self):
        claim = {
            "caller_file": "app/memory.py",
            "call_line": 4,
            "caller": "app.memory.wrapper",
            "target": "app.core.run_agent",
        }

        result = verify_claim(
            claim, self.result["facts"]
        )

        self.assertEqual(
            result["status"], "verified_structural"
        )

    def test_wrong_direction_rejected(self):
        claim = {
            "caller_file": "app/memory.py",
            "call_line": 4,
            "caller": "app.core.run_agent",
            "target": "app.memory.wrapper",
        }

        result = verify_claim(
            claim, self.result["facts"]
        )

        self.assertEqual(
            result["status"], "contradicted"
        )

    def test_wrong_argument_rejected(self):
        claim = {
            "caller_file": "app/memory.py",
            "call_line": 4,
            "arguments": ["wrong_message"],
        }

        result = verify_claim(
            claim, self.result["facts"]
        )

        self.assertEqual(
            result["status"], "contradicted"
        )

    def test_branch_verified(self):
        claim = {
            "caller_file": "app/memory.py",
            "call_line": 4,
            "conditional_context": [
                {
                    "line": 3,
                    "condition": "flag",
                    "branch": "true",
                }
            ],
        }

        result = verify_claim(
            claim, self.result["facts"]
        )

        self.assertEqual(
            result["status"], "verified_structural"
        )

    def test_wrong_branch_rejected(self):
        claim = {
            "caller_file": "app/memory.py",
            "call_line": 4,
            "conditional_context": [
                {
                    "line": 3,
                    "condition": "flag",
                    "branch": "false",
                }
            ],
        }

        result = verify_claim(
            claim, self.result["facts"]
        )

        self.assertEqual(
            result["status"], "contradicted"
        )

    def test_missing_source_unsupported(self):
        result = verify_claim(
            {"target": "app.core.run_agent"},
            self.result["facts"]
        )

        self.assertEqual(
            result["status"], "unsupported"
        )

    def test_unknown_field_unsupported(self):
        result = verify_claim(
            {
                "caller_file": "app/memory.py",
                "call_line": 4,
                "guaranteed_success": True,
            },
            self.result["facts"]
        )

        self.assertEqual(
            result["status"], "unsupported"
        )

    def test_semantic_proof_not_claimed(self):
        result = verify_claim(
            {
                "caller_file": "app/memory.py",
                "call_line": 4,
            },
            self.result["facts"]
        )

        self.assertFalse(
            result["semantic_correctness_proven"]
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
