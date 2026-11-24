import unittest
from app.agent.code_visual_report import (
    build_html,
    explain_function,
    function_lines,
)

SOURCES = {
    "app/agent/core.py": (
        "async def run_agent(user_message):\n"
        "    result = user_message\n"
        "    return result\n"
    ),
    "app/agent/memory_agent.py": (
        "from app.agent.core import run_agent\n"
        "async def run_agent_with_memory(user_message):\n"
        "    result = await run_agent(user_message)\n"
        "    task_id = save_task(user_message, result)\n"
        "    return {'task_id': task_id}\n"
    ),
}


class Step35Tests(unittest.TestCase):
    def test_full_original_code(self):
        report = build_html(SOURCES)
        self.assertIn("전체 원본 코드", report)
        self.assertIn("return result", report)

    def test_two_column_layout(self):
        report = build_html(SOURCES)
        self.assertIn('class="comparison"', report)
        self.assertIn("원본 코드", report)
        self.assertIn("코드 설명", report)

    def test_line_references(self):
        items = explain_function(
            SOURCES["app/agent/memory_agent.py"],
            "app/agent/memory_agent.py",
            "run_agent_with_memory"
        )
        self.assertTrue(any(i["start"] == 3 for i in items))

    def test_call_direction(self):
        report = build_html(SOURCES)
        self.assertIn("호출하는 함수", report)
        self.assertIn("호출되는 함수", report)

    def test_original_function_range(self):
        lines = function_lines(
            SOURCES["app/agent/core.py"],
            "app/agent/core.py",
            "run_agent"
        )
        self.assertEqual(len(lines), 3)

    def test_html_escaping(self):
        modified = dict(SOURCES)
        modified["app/agent/core.py"] = (
            "async def run_agent(user_message):\n"
            "    return '<script>alert(1)</script>'\n"
        )
        report = build_html(modified)
        self.assertNotIn(
            "<script>alert(1)</script>", report
        )
        self.assertIn("&lt;script&gt;", report)


if __name__ == "__main__":
    unittest.main(verbosity=2)
