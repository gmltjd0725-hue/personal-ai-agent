import asyncio
import tempfile

from pathlib import Path
from unittest.mock import AsyncMock, patch

from app.agent.workspace_inspector import (
    parse_request,
    list_files,
    safe_file,
    search_file,
)
from app.inspect_cli import run_request


passed = 0
total = 10


def check(name, condition):
    global passed

    if condition:
        passed += 1
        print("PASS:", name)
    else:
        print("FAIL:", name)


def blocked(filename):
    try:
        safe_file(filename)
        return False
    except (PermissionError, ValueError):
        return True


async def main():
    with tempfile.TemporaryDirectory() as tmp:
        workspace = Path(tmp).resolve()

        (workspace / "notes.md").write_text(
            "ROS2 topic\nPython code\nROS2 node\n",
            encoding="utf-8",
        )

        (workspace / "report.txt").write_text(
            "Report data",
            encoding="utf-8",
        )

        (workspace / ".hidden.txt").write_text(
            "Private data",
            encoding="utf-8",
        )

        (workspace / "large.txt").write_text(
            "x" * (1024 * 1024 + 1),
            encoding="utf-8",
        )

        with patch(
            "app.agent.guarded_executor.WORKSPACE",
            workspace,
        ):
            check(
                "List command parsed",
                parse_request("파일 목록 보여줘").action
                == "list",
            )

            check(
                "Search command parsed",
                parse_request(
                    "notes.md에서 ROS2 검색해줘"
                ).keyword == "ROS2",
            )

            check(
                "Summary command parsed",
                parse_request(
                    "notes.md 요약해줘"
                ).action == "summarize",
            )

            files = list_files()

            check(
                "Workspace files listed",
                files == ["notes.md", "report.txt"],
            )

            matches = search_file("notes.md", "ROS2")

            check(
                "Keyword search returns line numbers",
                [item["line"] for item in matches]
                == [1, 3],
            )

            check(
                "Path traversal blocked",
                blocked("../secret.txt"),
            )

            check(
                "Hidden file blocked",
                blocked(".hidden.txt"),
            )

            check(
                "Oversized file blocked",
                blocked("large.txt"),
            )

            # Rejection must not invoke any tool.
            with patch(
                "app.inspect_cli.execute_operation",
                new_callable=AsyncMock,
            ) as tool:
                result = await run_request(
                    "notes.md 요약해줘",
                    lambda op, token: False,
                )

                check(
                    "Denied approval prevents execution",
                    result["status"] == "denied"
                    and tool.await_count == 0,
                )

            # Mocked model summary; no live Ollama needed.
            with patch(
                "app.agent.workspace_inspector.summarize_file",
                new_callable=AsyncMock,
                return_value="ROS2 내용 요약",
            ):
                result = await run_request(
                    "notes.md 요약해줘",
                    lambda op, token: True,
                )

                check(
                    "Approved summary workflow",
                    result["status"] == "success"
                    and result["result"] == "ROS2 내용 요약",
                )

    print(f"\nRESULT: {passed}/{total}")

    if passed != total:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
