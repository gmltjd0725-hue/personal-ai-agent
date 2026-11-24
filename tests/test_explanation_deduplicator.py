import unittest

from app.agent.explanation_deduplicator import (
    audit_duplicates,
    extract_claims,
    normalize,
)


class DuplicateAuditTests(unittest.TestCase):

    def test_remove_reference_prefix(self):
        self.assertEqual(
            normalize("[F1] 결과를 반환합니다."),
            normalize("[F2] 결과를 반환합니다.")
        )

    def test_preserve_original_text(self):
        claims = extract_claims("[F1] 함수가 호출됩니다.")
        self.assertEqual(
            claims[0]["text"],
            "[F1] 함수가 호출됩니다."
        )

    def test_exact_duplicate(self):
        report = audit_duplicates(
            "[F1] 결과를 반환합니다.\n"
            "[F2] 결과를 반환합니다."
        )
        self.assertEqual(
            len(report["exact_duplicate_pairs"]), 1
        )

    def test_different_facts_not_exact(self):
        report = audit_duplicates(
            "[F1] result에 값을 저장합니다.\n"
            "[F2] task_id에 값을 저장합니다."
        )
        self.assertEqual(
            len(report["exact_duplicate_pairs"]), 0
        )

    def test_similar_explanations_flagged(self):
        report = audit_duplicates(
            "[F1] 이 함수는 사용자 메시지를 처리하고 결과를 반환합니다.\n"
            "[F2] 이 함수는 사용자 메시지를 처리한 다음 결과를 반환합니다.",
            threshold=0.6
        )
        self.assertGreaterEqual(
            len(report["similar_pairs_for_review"]), 1
        )

    def test_no_automatic_deletion(self):
        report = audit_duplicates(
            "[F1] 같은 설명\n[F2] 같은 설명"
        )
        self.assertFalse(report["automatic_deletion"])
        self.assertFalse(report["semantic_equivalence_proven"])

    def test_empty_input(self):
        report = audit_duplicates("")
        self.assertEqual(report["total_claims"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
