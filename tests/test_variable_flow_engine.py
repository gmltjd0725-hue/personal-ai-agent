import ast
import unittest

from app.agent.variable_flow_engine import (
    analyze_variable_flows,
)


def inspect_source(source):
    function = ast.parse(source).body[0]
    return analyze_variable_flows(function)


class VariableFlowTests(unittest.TestCase):

    def test_reads_inside_function_arguments(self):
        source = (
            "def process():\n"
            "    result = tool()\n"
            "    executed.append({'result': result})\n"
            "    print(str(result))\n"
        )

        variables, flows = inspect_source(source)

        self.assertEqual(
            variables["result"]["read_lines"],
            [3, 4],
        )

    def test_for_loop_target_definition(self):
        source = (
            "def process(items):\n"
            "    for call in items:\n"
            "        print(call)\n"
        )

        variables, flows = inspect_source(source)

        self.assertIn(
            2, variables["call"]["assignment_lines"]
        )
        self.assertIn(
            3, variables["call"]["read_lines"]
        )

    def test_both_branch_definitions(self):
        source = (
            "def process(flag):\n"
            "    if flag:\n"
            "        result = 1\n"
            "    else:\n"
            "        result = 2\n"
            "    save(result)\n"
            "    return result\n"
        )

        variables, flows = inspect_source(source)

        self.assertEqual(
            variables["result"]["assignment_lines"],
            [3, 5]
        )
        self.assertEqual(
            variables["result"]["read_lines"],
            [6, 7]
        )

        for read_line in (6, 7):
            matches = [
                item for item in flows
                if item["variable"] == "result"
                and item["read_line"] == read_line
            ]

            self.assertEqual(
                matches[0]["possible_definition_lines"],
                [3, 5]
            )

    def test_opposite_branch_excluded(self):
        source = (
            "def process(flag):\n"
            "    if flag:\n"
            "        result = 1\n"
            "        print(result)\n"
            "    else:\n"
            "        result = 2\n"
        )

        variables, flows = inspect_source(source)

        match = next(
            item for item in flows
            if item["variable"] == "result"
            and item["read_line"] == 4
        )

        self.assertEqual(
            match["possible_definition_lines"],
            [3]
        )

    def test_function_parameter(self):
        source = (
            "def process(message):\n"
            "    return message\n"
        )

        variables, flows = inspect_source(source)

        self.assertIn(
            1, variables["message"]["assignment_lines"]
        )
        self.assertIn(
            2, variables["message"]["read_lines"]
        )

    def test_nested_function_not_attributed(self):
        source = (
            "def outer():\n"
            "    def inner():\n"
            "        missing = 1\n"
            "    return 2\n"
        )

        variables, flows = inspect_source(source)

        self.assertNotIn("missing", variables)

    def test_unresolved_external_reference(self):
        source = (
            "def process():\n"
            "    return unknown_value\n"
        )

        variables, flows = inspect_source(source)

        self.assertEqual(
            variables["unknown_value"]["read_lines"],
            [2]
        )

        match = next(
            item for item in flows
            if item["variable"] == "unknown_value"
        )

        self.assertEqual(
            match["status"], "source_unresolved"
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
