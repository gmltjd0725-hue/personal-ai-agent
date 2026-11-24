import asyncio
import tempfile
from pathlib import Path
from unittest.mock import patch, AsyncMock

from app.agent.search_summary import (
    parse_request,
    run_query,
)


passed = 0
total = 8


def check(name, condition):
    global passed

    if condition:
        passed += 1
        print("PASS:", name)
    else:
        print("FAIL:", name)


async def main():
    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp).resolve()

        (ws / "notes.md").write_text(
            "ROS2 topic\nPython code\nROS2 node",
            encoding="utf-8",
        )

        (ws / "report.txt").write_text(
            "ROS2 communication",
            encoding="utf-8",
        )

        with patch(
            "app.agent.guarded_executor.WORKSPACE",
            ws,
        ):
            check(
                "Natural language parsed",
                parse_request(
                    "전체 파일에서 ROS2 검색하고 요약해줘"
                ) == "ROS2",
            )

            with patch(
                "app.agent.search_summary.search_workspace"
            ) as search:
                result = await run_query(
                    "모든 파일 삭제해줘",
                    lambda keyword, token: True,
                )

                check(
                    "Unsupported operation rejected",
                    result["status"] == "rejected"
                    and search.call_count == 0,
                )

            with patch(
                "app.agent.search_summary.search_workspace"
            ) as search:
                result = await run_query(
                    "전체 파일에서 ROS2 검색하고 요약해줘",
                    lambda keyword, token: False,
                )

                check(
                    "Approval denial blocks search",
                    result["status"] == "denied"
                    and search.call_count == 0,
                )

            with patch(
                "app.agent.search_summary.summarize_matches",
                new_callable=AsyncMock,
                return_value="ROS2 관련 내용입니다.",
            ) as model:
                result = await run_query(
                    "전체 파일에서 ROS2 검색하고 요약해줘",
                    lambda keyword, token: True,
                )

                check(
                    "Approved search and summary succeeds",
                    result["status"] == "success"
                    and result["summary"]
                    == "ROS2 관련 내용입니다.",
                )

                check(
                    "Model invoked once",
                    model.await_count == 1,
                )

                check(
                    "Evidence filename and line verified",
                    [
                        (m["filename"], m["line"])
                        for m in result["evidence"]
                    ] == [
                        ("notes.md", 1),
                        ("notes.md", 3),
                        ("report.txt", 1),
                    ],
                )

                check(
                    "Execution time measured",
                    result["elapsed_ms"] >= 0
                    and result["total_matches"] == 3,
                )

            with patch(
                "app.agent.search_summary.summarize_matches",
                new_callable=AsyncMock,
                side_effect=ConnectionError("offline"),
            ):
                result = await run_query(
                    "전체 파일에서 ROS2 검색하고 요약해줘",
                    lambda keyword, token: True,
                )

                check(
                    "Model failure handled",
                    result["status"] == "failed"
                    and result["error"] == "ConnectionError",
                )

    print(f"\nRESULT: {passed}/{total}")

    if passed != total:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
