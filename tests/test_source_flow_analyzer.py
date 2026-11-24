import unittest

from app.agent.source_flow_analyzer import (
    analyze_function,
    render_markdown,
)


class Step41BTests(unittest.TestCase):

    def test_if_else_context(self):
        source = (
            "def process(flag):\n"
            "    if flag:\n"
            "        result = 1\n"
            "    else:\n"
            "        result = 2\n"
            "    return result\n"
        )

        data = analyze_function(source, "process")
        assignments = [
            item for item in data["events"]
            if item["kind"] == "assignment"
        ]

        self.assertEqual(
            assignments[0]["contexts"][-1]["branch"],
            "true"
        )
        self.assertEqual(
            assignments[1]["contexts"][-1]["branch"],
            "false"
        )

    def test_variable_assignment_and_read(self):
        source = (
            "def process(message):\n"
            "    result = helper(message)\n"
            "    return result\n"
        )

        data = analyze_function(source, "process")
        self.assertEqual(
            data["variables"]["result"][
                "assignment_lines"
            ],
            [2]
        )
        self.assertEqual(
            data["variables"]["result"]["read_lines"],
            [3]
        )

    def test_try_except_finally(self):
        source = (
            "def process():\n"
            "    try:\n"
            "        raise ValueError('bad')\n"
            "    except ValueError:\n"
            "        x = 1\n"
            "    finally:\n"
            "        x = 2\n"
        )

        data = analyze_function(source, "process")
        self.assertEqual(data["try_blocks"], 1)
        self.assertEqual(data["explicit_raises"], 1)

        assignments = [
            e for e in data["events"]
            if e["kind"] == "assignment"
        ]

        self.assertEqual(
            assignments[0]["contexts"][-1]["branch"],
            "except"
        )
        self.assertEqual(
            assignments[1]["contexts"][-1]["branch"],
            "finally"
        )

    def test_nested_function_not_misattributed(self):
        source = (
            "def outer():\n"
            "    def inner():\n"
            "        raise RuntimeError()\n"
            "    return inner\n"
        )

        data = analyze_function(source, "outer")
        self.assertEqual(data["explicit_raises"], 0)

    def test_no_runtime_success_claim(self):
        source = (
            "def process():\n"
            "    response.raise_for_status()\n"
        )

        data = analyze_function(source, "process")
        self.assertEqual(data["explicit_raises"], 0)
        self.assertEqual(data["try_blocks"], 0)

    def test_missing_function_rejected(self):
        with self.assertRaises(ValueError):
            analyze_function(
                "def other():\n    pass\n",
                "missing"
            )

    def test_markdown_has_limits(self):
        source = (
            "def process(x):\n"
            "    return x\n"
        )

        result = analyze_function(source, "process")
        report = {
            "commit": "a" * 40,
            "functions": {
                "app/test.py": result
            }
        }

        markdown = render_markdown(report)

        self.assertIn("실제 실행", markdown)
        self.assertIn("변수의 대입", markdown)


if __name__ == "__main__":
    unittest.main(verbosity=2)
