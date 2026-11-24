import unittest

from app.agent.github_ast_bridge import build_ast_context


class GitHubASTBridgeTests(unittest.TestCase):

    def setUp(self):
        self.sources = {
            "app/agent/core.py": (
                "async def run_agent(user_message):\n"
                "    if not tool_calls:\n"
                "        return {'response': 'ok'}\n"
                "    for call in tool_calls:\n"
                "        result = execute_tool(call)\n"
                "    return {'response': result}\n"
            ),
            "app/agent/memory_agent.py": (
                "async def run_agent_with_memory(user_message):\n"
                "    if is_memory_question:\n"
                "        result = {'response': 'memory'}\n"
                "    else:\n"
                "        result = await run_agent(user_message)\n"
                "    task_id = save_task(result)\n"
                "    return {**result, 'task_id': task_id}\n"
            ),
        }

        self.question = (
            "run_agent()와 run_agent_with_memory()의 "
            "호출 관계와 반환값을 분석해 줘"
        )

    def test_function_definitions(self):
        output = build_ast_context(
            self.question, self.sources
        )
        self.assertIn("함수: run_agent()", output)
        self.assertIn(
            "함수: run_agent_with_memory()", output
        )

    def test_condition(self):
        output = build_ast_context(
            self.question, self.sources
        )
        self.assertIn("not tool_calls", output)
        self.assertIn("is_memory_question", output)

    def test_call_direction(self):
        output = build_ast_context(
            self.question, self.sources
        )
        self.assertIn(
            "run_agent_with_memory() -> run_agent()",
            output
        )

    def test_final_return(self):
        output = build_ast_context(
            self.question, self.sources
        )
        self.assertIn("'task_id': task_id", output)

    def test_save_task_assignment(self):
        output = build_ast_context(
            self.question, self.sources
        )
        self.assertIn("save_task(result)", output)

    def test_unmatched_function(self):
        output = build_ast_context(
            "없는_함수() 설명",
            self.sources
        )
        self.assertIn("미확인", output)

    def test_invalid_source_skipped(self):
        output = build_ast_context(
            self.question,
            {"broken.py": "def invalid(:\n pass"}
        )
        self.assertIn("미확인", output)

    def test_truncation_notice(self):
        output = build_ast_context(
            self.question,
            self.sources,
            max_chars=200
        )
        self.assertIn("TRUNCATED", output)


if __name__ == "__main__":
    unittest.main(verbosity=2)
