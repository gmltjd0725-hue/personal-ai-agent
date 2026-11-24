import asyncio
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

from app.agent.grounded_answer import (
    parse_request,
    verify_citations,
    run_grounded_query,
)


passed = 0
total = 10


def check(label, condition):
    global passed

    if condition:
        passed += 1
        print("PASS:", label)
    else:
        print("FAIL:", label)


async def main():
    with tempfile.TemporaryDirectory() as tmp:
        workspace = Path(tmp).resolve()

        (workspace / "notes.md").write_text(
            "ROS2 node\nROS2 topic\n",
            encoding="utf-8",
        )

        (workspace / "report.txt").write_text(
            "ROS2 communication",
            encoding="utf-8",
        )

        with patch(
            "app.agent.guarded_executor.WORKSPACE",
            workspace,
        ):
            check(
                "Natural language parsed",
                parse_request(
                    "전체 파일에서 ROS2 검색하고 근거 검증해줘"
                ) == "ROS2",
            )

            with patch(
                "app.agent.grounded_answer.search_workspace"
            ) as search:
                result = await run_grounded_query(
                    "모든 파일 삭제해줘",
                    lambda keyword, token: True,
                )

                check(
                    "Unsupported request blocked",
                    result["status"] == "rejected"
                    and search.call_count == 0,
                )

            with patch(
                "app.agent.grounded_answer.search_workspace"
            ) as search:
                result = await run_grounded_query(
                    "전체 파일에서 ROS2 검색하고 근거 검증해줘",
                    lambda keyword, token: False,
                )

                check(
                    "Approval rejection blocks search",
                    result["status"] == "denied"
                    and search.call_count == 0,
                )

            evidence = [
                {"filename": "notes.md", "line": 1, "text": "ROS2 node"},
                {"filename": "notes.md", "line": 2, "text": "ROS2 topic"},
            ]

            check(
                "Valid citation recognized",
                verify_citations(
                    "관련 내용 [1] [2]", evidence
                )["citation_status"] == "present",
            )

            check(
                "Invented citation detected",
                verify_citations(
                    "관련 내용 [99]", evidence
                )["invalid_ids"] == [99],
            )

            check(
                "Missing citations identified",
                verify_citations(
                    "인용 없는 설명", evidence
                )["citation_status"] == "missing",
            )

            check(
                "Citation is not proof of factual truth",
                verify_citations(
                    "틀릴 수 있는 주장 [1]", evidence
                )["semantic_truth_verified"] is False,
            )

            with patch(
                "app.agent.grounded_answer.summarize_matches",
                new_callable=AsyncMock,
                return_value="ROS2 노드와 토픽을 다룹니다 [1] [2].",
            ):
                result = await run_grounded_query(
                    "전체 파일에서 ROS2 검색하고 근거 검증해줘",
                    lambda keyword, token: True,
                )

                check(
                    "Approved grounded answer succeeds",
                    result["status"] == "success"
                    and len(result["sources"]) == 3,
                )

                check(
                    "Source filename and line retained",
                    result["sources"][0]["filename"]
                    == "notes.md"
                    and result["sources"][0]["line"] == 1,
                )

            with patch(
                "app.agent.grounded_answer.summarize_matches",
                new_callable=AsyncMock,
                side_effect=ConnectionError("offline"),
            ):
                result = await run_grounded_query(
                    "전체 파일에서 ROS2 검색하고 근거 검증해줘",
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
