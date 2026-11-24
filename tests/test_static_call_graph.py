import unittest

from app.agent.static_call_graph import (
    analyze_sources,
    module_name,
    safe_relative,
)


class Step38Tests(unittest.TestCase):

    def test_module_name(self):
        self.assertEqual(
            module_name("app/agent/core.py"),
            "app.agent.core"
        )

    def test_safe_path(self):
        with self.assertRaises(ValueError):
            safe_relative("../secret.py")

    def test_direct_call(self):
        sources = {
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

        report = analyze_sources(sources)
        calls = report["resolved_calls"]

        self.assertEqual(len(calls), 1)
        self.assertEqual(
            calls[0]["target"],
            "app.core.run_agent"
        )
        self.assertEqual(
            calls[0]["received_in"],
            "result"
        )
        self.assertEqual(
            calls[0]["arguments"],
            ["message"]
        )

    def test_if_else_branch(self):
        sources = {
            "app/core.py": (
                b"def run_agent(message):\n"
                b"    return message\n"
            ),
            "app/memory.py": (
                b"from app.core import run_agent\n"
                b"def memory(message, flag):\n"
                b"    if flag:\n"
                b"        return 'skip'\n"
                b"    else:\n"
                b"        return run_agent(message)\n"
            ),
        }

        report = analyze_sources(sources)
        call = report["resolved_calls"][0]

        self.assertEqual(
            call["conditional_context"][0]["branch"],
            "false"
        )

    def test_dynamic_target_not_invented(self):
        sources = {
            "app/core.py": (
                b"def run_agent(message):\n"
                b"    return message\n"
                b"def wrapper(obj, message):\n"
                b"    return obj.run_agent(message)\n"
            ),
        }

        report = analyze_sources(sources)

        self.assertFalse(
            report["resolved_calls"]
        )
        self.assertTrue(
            report["other_calls"]
        )

    def test_nested_function_not_misattributed(self):
        sources = {
            "app/core.py": (
                b"def run_agent():\n"
                b"    return 1\n"
                b"def outer():\n"
                b"    def inner():\n"
                b"        run_agent()\n"
                b"    return inner\n"
            ),
        }

        report = analyze_sources(sources)

        self.assertFalse(
            report["resolved_calls"]
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
