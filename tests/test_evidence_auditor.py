import copy
import unittest

from app.agent.static_call_graph import analyze_sources
from app.agent.evidence_explainer import (
    build_entries,
    render_markdown,
)
from app.agent.evidence_auditor import audit


class Step40Tests(unittest.TestCase):

    def setUp(self):
        self.sources = {
            "app/core.py": (
                b"def run_agent(message):\n"
                b"    return message\n"
            ),
            "app/memory.py": (
                b"from app.core import run_agent\n"
                b"async def memory(message):\n"
                b"    result = await run_agent(message)\n"
                b"    return result\n"
            ),
        }

        graph = analyze_sources(self.sources)
        self.entries = build_entries(
            self.sources, graph
        )

        self.report = {
            "step": 39,
            "commit": "a" * 40,
            "source_files": 2,
            "resolved_calls": len(graph["resolved_calls"]),
            "unresolved_calls": len(graph["other_calls"]),
            "entries": self.entries,
            "status": "success",
        }

    def check(self, report):
        return audit(
            self.sources,
            "a" * 40,
            report,
            render_markdown(report)
        )

    def test_valid_report(self):
        result = self.check(self.report)
        self.assertEqual(
            result["status"], "success"
        )

    def test_missing_explanation(self):
        report = copy.deepcopy(self.report)
        report["entries"] = []

        result = self.check(report)

        self.assertEqual(
            result["status"], "failed"
        )
        self.assertEqual(
            result["missing_explanations"], 1
        )

    def test_modified_source_evidence(self):
        report = copy.deepcopy(self.report)
        report["entries"][0]["code"] = (
            "3  invented_function()"
        )

        result = self.check(report)

        self.assertEqual(
            result["status"], "failed"
        )

    def test_wrong_call_target(self):
        report = copy.deepcopy(self.report)
        report["entries"][0]["target"] = (
            "app.core.unknown"
        )

        result = self.check(report)

        self.assertEqual(
            result["status"], "failed"
        )

    def test_wrong_argument_explanation(self):
        report = copy.deepcopy(self.report)
        report["entries"][0]["explanation"][
            "inputs"
        ] = "전달 인자: invented"

        result = self.check(report)

        self.assertEqual(
            result["status"], "failed"
        )

    def test_markdown_tampering(self):
        result = audit(
            self.sources,
            "a" * 40,
            self.report,
            "잘못 수정된 Markdown"
        )

        self.assertEqual(
            result["status"], "failed"
        )

    def test_semantic_limit_explicit(self):
        result = self.check(self.report)

        self.assertFalse(
            result["semantic_correctness_proven"]
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
