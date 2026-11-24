import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from app.agent import github_code_qa as qa


CORE = (
    "async def run_agent(message):\n"
    "    if not tool_calls:\n"
    "        return {'response': 'ok'}\n"
    "    return {'response': 'tool'}\n"
)

MEMORY = (
    "async def run_agent_with_memory(message):\n"
    "    if is_memory_question:\n"
    "        result = {'response': 'memory'}\n"
    "    else:\n"
    "        result = await run_agent(message)\n"
    "    task_id = save_task(result)\n"
    "    return {**result, 'task_id': task_id}\n"
)


class GitHubASTIntegrationTests(unittest.TestCase):

    def test_real_question_path_uses_ast(self):
        blobs = {
            "sha_core": CORE,
            "sha_memory": MEMORY,
        }

        selected = [
            ("app/agent/core.py", "sha_core"),
            ("app/agent/memory_agent.py", "sha_memory"),
        ]

        question = (
            "app/agent/core.py의 run_agent()와 "
            "app/agent/memory_agent.py의 "
            "run_agent_with_memory() 호출 관계를 설명해 줘."
        )

        async def fake_explain(prompt, evidence):
            self.assertIn(
                "run_agent_with_memory() -> run_agent()",
                prompt,
            )
            self.assertIn(
                "'task_id': task_id",
                prompt,
            )
            self.assertIn("not tool_calls", prompt)
            self.assertEqual(len(evidence), 2)
            return "정적 코드 근거를 수신했습니다. [1]"

        with (
            patch.object(
                qa,
                "select_files",
                return_value=(selected, 2),
            ) as file_select,
            patch.object(
                qa,
                "read_blob",
                side_effect=lambda sha: blobs[sha],
            ) as blob_reader,
            patch.object(
                qa,
                "explain_code",
                new_callable=AsyncMock,
            ) as explainer,
        ):
            explainer.side_effect = fake_explain

            result = asyncio.run(
                qa.run_question(
                    question,
                    lambda question, token: True,
                )
            )

        self.assertEqual(result["status"], "success")
        self.assertEqual(
            result["verification"]["citation_status"],
            "present",
        )
        self.assertEqual(file_select.call_count, 1)
        self.assertEqual(blob_reader.call_count, 2)
        explainer.assert_awaited_once()

    def test_bridge_is_available(self):
        self.assertTrue(callable(qa.build_ast_context))


if __name__ == "__main__":
    unittest.main(verbosity=2)
