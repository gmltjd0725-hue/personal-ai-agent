import unittest

from app.agent.evidence_explainer import (
    branch_explanation,
    build_entries,
    describe_call,
    render_markdown,
)
from app.agent.static_call_graph import analyze_sources


class Step39Tests(unittest.TestCase):

    def setUp(self):
        self.sources = {
            "app/core.py": (
                b"def run_agent(message):\n"
                b"    return {'response': message}\n"
            ),
            "app/memory.py": (
                b"from app.core import run_agent\n"
                b"async def memory(message, flag):\n"
                b"    if flag:\n"
                b"        return {'response': 'history'}\n"
                b"    else:\n"
                b"        result = await run_agent(message)\n"
                b"    return result\n"
            ),
        }
        self.graph = analyze_sources(self.sources)

    def test_one_resolved_call(self):
        self.assertEqual(
            len(self.graph["resolved_calls"]), 1
        )

    def test_caller_target(self):
        entry = build_entries(self.sources, self.graph)[0]
        self.assertEqual(entry["caller"], "app.memory.memory")
        self.assertEqual(entry["target"], "app.core.run_agent")

    def test_source_line(self):
        entry = build_entries(self.sources, self.graph)[0]
        self.assertIn(
            "result = await run_agent(message)",
            entry["code"]
        )

    def test_argument_description(self):
        item = self.graph["resolved_calls"][0]
        explanation = describe_call(item)
        self.assertIn("`message`", explanation["inputs"])

    def test_result_receiver(self):
        item = self.graph["resolved_calls"][0]
        explanation = describe_call(item)
        self.assertIn("`result`", explanation["receiver"])

    def test_branch_description(self):
        item = self.graph["resolved_calls"][0]
        explanation = branch_explanation(
            item["conditional_context"]
        )
        self.assertIn("거짓", explanation)

    def test_later_variable_use(self):
        entry = build_entries(self.sources, self.graph)[0]
        self.assertIn(7, entry["later_variable_use_lines"])

    def test_markdown_generation(self):
        entries = build_entries(self.sources, self.graph)
        report = {
            "commit": "a" * 40,
            "source_files": 2,
            "entries": entries,
            "unresolved_calls": len(self.graph["other_calls"]),
        }
        markdown = render_markdown(report)

        self.assertIn("실제 원본 코드", markdown)
        self.assertIn("코드 설명", markdown)
        self.assertIn("app.core.run_agent", markdown)

    def test_no_invented_dynamic_target(self):
        sources = {
            "app/core.py": (
                b"def wrapper(obj):\n"
                b"    return obj.unknown()\n"
            )
        }

        graph = analyze_sources(sources)
        self.assertEqual(build_entries(sources, graph), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
