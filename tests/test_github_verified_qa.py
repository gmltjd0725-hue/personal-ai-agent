import asyncio
import unittest
from unittest.mock import patch, AsyncMock

from app.agent.github_verified_qa import (
    validate_question,
    verified_facts,
    build_evidence,
    filter_explanation,
    run_question,
)

QUESTION = (
    "run_agent 함수가 어떤 역할을 하고, "
    "memory_agent.py와 어떻게 연결되는지 설명해 줘."
)

SOURCES = {
    "app/agent/core.py": (
        "async def run_agent(message):\n"
        "    return {'response': message}\n"
    ),
    "app/agent/memory_agent.py": (
        "from app.agent.core import run_agent\n"
        "async def run_agent_with_memory(message):\n"
        "    return await run_agent(message)\n"
    ),
}


class Step33Tests(unittest.IsolatedAsyncioTestCase):

    def test_question(self):
        self.assertEqual(
            validate_question(QUESTION).symbol,
            "run_agent",
        )

    def test_verified_direction(self):
        facts = verified_facts(SOURCES)
        self.assertEqual(
            (facts["caller"], facts["callee"]),
            ("run_agent_with_memory", "run_agent"),
        )

    def test_call_line(self):
        self.assertEqual(
            verified_facts(SOURCES)["call_line"], 3
        )

    def test_source_evidence(self):
        evidence = build_evidence(SOURCES)
        self.assertEqual(len(evidence), 2)
        self.assertIn(
            "return await run_agent",
            evidence[1]["excerpt"],
        )

    def test_reverse_explanation_hidden(self):
        self.assertIsNone(
            filter_explanation(
                "run_agent가 run_agent_with_memory를 호출"
            )
        )

    async def test_denied_before_access(self):
        with patch(
            "app.agent.github_verified_qa.fetch_sources"
        ) as fetch:
            result = await run_question(
                QUESTION,
                lambda q, token: False,
            )
            self.assertEqual(result["status"], "denied")
            fetch.assert_not_called()

    async def test_success(self):
        with patch(
            "app.agent.github_verified_qa.fetch_sources",
            return_value=SOURCES,
        ), patch(
            "app.agent.github_verified_qa.explain_roles",
            new_callable=AsyncMock,
            return_value="AI 요청을 처리하고 기록을 활용합니다.",
        ):
            result = await run_question(
                QUESTION,
                lambda q, token: True,
            )
            self.assertEqual(result["status"], "success")
            self.assertEqual(
                result["verified"]["caller"],
                "run_agent_with_memory",
            )

    async def test_model_failure_keeps_ast_facts(self):
        with patch(
            "app.agent.github_verified_qa.fetch_sources",
            return_value=SOURCES,
        ), patch(
            "app.agent.github_verified_qa.explain_roles",
            new_callable=AsyncMock,
            side_effect=ConnectionError("offline"),
        ):
            result = await run_question(
                QUESTION,
                lambda q, token: True,
            )
            self.assertEqual(result["status"], "partial")
            self.assertIsNone(result["ai_explanation"])
            self.assertEqual(
                result["verified"]["callee"],
                "run_agent",
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
