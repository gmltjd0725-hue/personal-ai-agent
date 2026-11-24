
import unittest
from app.agent.general_evidence_guard import audit_answer

SOURCE = {
    "src/sample.py": (
        "def process(data):\n"
        "    result = data[0]['value']\n"
        "    return result\n"
    )
}

EVIDENCE = [{
    "id": 1,
    "file": "src/sample.py",
    "excerpt": "sample"
}]


class EvidenceGuardTests(unittest.TestCase):

    def test_real_expression(self):
        report = audit_answer(
            "Uses `data[0]['value']`. [1]",
            SOURCE,
            EVIDENCE
        )
        self.assertEqual(
            report["expressions_needing_review"], 0
        )
        self.assertFalse(
            report["semantic_truth_verified"]
        )

    def test_unknown_expression(self):
        report = audit_answer(
            "Uses `other[0]['result']`. [1]",
            SOURCE,
            EVIDENCE
        )
        self.assertEqual(
            report["expressions_needing_review"], 1
        )

    def test_unknown_citation(self):
        report = audit_answer(
            "Explanation [9]",
            SOURCE,
            EVIDENCE
        )
        self.assertEqual(
            report["unknown_citation_ids"], [9]
        )

    def test_array_index_not_citation(self):
        report = audit_answer(
            "`data[0]['value']`",
            SOURCE,
            EVIDENCE
        )
        self.assertEqual(
            report["unknown_citation_ids"], []
        )

    def test_generic_function(self):
        sources = {
            "other.py": (
                "def custom(obj):\n"
                "    return obj.attribute\n"
            )
        }
        report = audit_answer(
            "`obj.attribute`",
            sources,
            []
        )
        self.assertEqual(
            report["expressions_needing_review"], 0
        )

    def test_invalid_expression_not_verified(self):
        report = audit_answer(
            "`not valid !`",
            SOURCE,
            EVIDENCE
        )
        self.assertEqual(
            report["expressions_reviewed"], 0
        )
        self.assertFalse(
            report["semantic_truth_verified"]
        )
