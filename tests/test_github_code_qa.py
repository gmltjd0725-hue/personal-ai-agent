import asyncio
from unittest.mock import AsyncMock, patch

from app.agent.github_code_qa import (
    parse_question,
    select_files,
    collect_evidence,
    run_question,
)


passed = 0
total = 10

QUESTION = (
    "run_agent 함수가 어떤 역할을 하고, "
    "memory_agent.py와 어떻게 연결되는지 설명해 줘."
)

FAKE_FILES = [
    ("app/agent/core.py", "a" * 40),
    ("app/agent/memory_agent.py", "b" * 40),
    ("app/other.py", "c" * 40),
]


def check(name, condition):
    global passed
    if condition:
        passed += 1
        print("PASS:", name)
    else:
        print("FAIL:", name)


def fake_blob(sha):
    if sha == "a" * 40:
        return (
            "async def run_agent(user_message: str):\n"
            "    return {'message': user_message}\n"
        )

    if sha == "b" * 40:
        return (
            "from app.agent.core import run_agent\n"
            "async def run_agent_with_memory(message):\n"
            "    return await run_agent(message)\n"
        )

    return "def unrelated():\n    return None\n"


async def main():
    question = parse_question(QUESTION)

    check(
        "Natural language question accepted",
        question.symbol == "run_agent",
    )

    check(
        "Related filename extracted",
        question.filenames == ("memory_agent.py",),
    )

    with patch(
        "app.agent.github_code_qa.list_python_files",
        return_value=FAKE_FILES,
    ), patch(
        "app.agent.github_code_qa.read_blob",
        side_effect=fake_blob,
    ):
        selected, file_count = select_files(question)

        check(
            "Relevant file prioritized",
            selected[0][0] == "app/agent/memory_agent.py",
        )

        search = collect_evidence(question)

        check(
            "Actual definitions identified",
            any(
                e["file"] == "app/agent/core.py"
                for e in search["evidence"]
            ),
        )

        check(
            "Cross-file reference identified",
            any(
                e["file"] == "app/agent/memory_agent.py"
                for e in search["evidence"]
            ),
        )

        with patch(
            "app.agent.github_code_qa.explain_code",
            new_callable=AsyncMock,
            return_value=(
                "기본 실행 함수입니다 [1]. "
                "메모리 모듈에서 호출합니다 [2]."
            ),
        ) as model:
            result = await run_question(
                QUESTION,
                lambda question, token: True,
            )

            check(
                "Approved question answered",
                result["status"] == "success",
            )

            check(
                "Ollama analysis invoked",
                model.await_count == 1,
            )

            check(
                "Code evidence returned",
                len(result["search"]["evidence"]) >= 2,
            )

    with patch(
        "app.agent.github_code_qa.collect_evidence"
    ) as search:
        result = await run_question(
            QUESTION,
            lambda question, token: False,
        )

        check(
            "Approval denial prevents GitHub access",
            result["status"] == "denied"
            and search.call_count == 0,
        )

    with patch(
        "app.agent.github_code_qa.collect_evidence"
    ) as search:
        result = await run_question(
            "컴퓨터의 모든 파일 삭제해줘",
            lambda question, token: True,
        )

        check(
            "Unsupported request rejected",
            result["status"] == "rejected"
            and search.call_count == 0,
        )

    print(f"\nRESULT: {passed}/{total}")

    if passed != total:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
