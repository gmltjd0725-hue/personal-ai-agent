import unittest
from unittest.mock import patch

from app.agent.code_factual_explainer import (
    analyze_function,
    analyze_sources,
    build_report,
    fetch_sources,
)

CORE = (
    "async def run_agent(user_message):\n"
    "    response = client.post('/api')\n"
    "    return response\n"
)

MEMORY = (
    "from app.agent.core import run_agent\n"
    "\n"
    "async def run_agent_with_memory(user_message):\n"
    "    history = get_recent_tasks(limit=5)\n"
    "    if history:\n"
    "        result = await run_agent(user_message)\n"
    "    else:\n"
    "        result = await run_agent(user_message)\n"
    "    save_task(user_message, result)\n"
    "    return result\n"
)

SOURCES = {
    "app/agent/core.py": CORE,
    "app/agent/memory_agent.py": MEMORY,
}


class Tests(unittest.TestCase):
    def test_function_definition(self):
        data = analyze_function(
            "app/agent/core.py", CORE, "run_agent"
        )
        self.assertEqual(data["line"], 1)

    def test_input_argument(self):
        data = analyze_function(
            "app/agent/core.py", CORE, "run_agent"
        )
        self.assertEqual(data["arguments"], ["user_message"])

    def test_async_function(self):
        data = analyze_function(
            "app/agent/core.py", CORE, "run_agent"
        )
        self.assertTrue(data["async"])

    def test_call_detection(self):
        data = analyze_function(
            "app/agent/memory_agent.py",
            MEMORY, "run_agent_with_memory"
        )
        self.assertTrue(
            any(
                "get_recent_tasks()" in item.detail
                or "이전 작업 기록" in item.detail
                for item in data["findings"]
            )
        )

    def test_branch_detection(self):
        data = analyze_function(
            "app/agent/memory_agent.py",
            MEMORY, "run_agent_with_memory"
        )
        self.assertTrue(
            any(
                item.category == "조건문"
                for item in data["findings"]
            )
        )

    def test_return_detection(self):
        data = analyze_function(
            "app/agent/core.py", CORE, "run_agent"
        )
        self.assertTrue(
            any(
                item.category == "반환"
                for item in data["findings"]
            )
        )

    def test_verified_call_direction(self):
        result = analyze_sources(SOURCES)
        relation = result["relation"]
        self.assertEqual(
            (relation["caller"], relation["callee"]),
            ("run_agent_with_memory", "run_agent"),
        )
        self.assertIn(
            "CALL DIRECTION: VERIFIED",
            build_report(result),
        )

    def test_real_github_reader_mock(self):
        with patch(
            "app.agent.code_factual_explainer.list_python_files",
            return_value=[
                ("app/agent/core.py", "a" * 40),
                ("app/agent/memory_agent.py", "b" * 40),
            ],
        ), patch(
            "app.agent.code_factual_explainer.read_blob",
            side_effect=lambda sha: (
                CORE if sha == "a" * 40 else MEMORY
            ),
        ):
            self.assertEqual(fetch_sources(), SOURCES)


if __name__ == "__main__":
    unittest.main(verbosity=2)
