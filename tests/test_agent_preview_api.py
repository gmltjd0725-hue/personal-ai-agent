from pathlib import Path
import tempfile
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.agent.task_plan import (
    TaskPlan,
    TaskStep,
    PlanStatus,
)


def mock_plan():
    return TaskPlan(
        user_request="notes.md 파일 읽어줘",
        objective="Read workspace file",
        steps=[
            TaskStep(
                step_id=1,
                description="Read file",
                requires_approval=True,
            )
        ],
        status=PlanStatus.AWAITING_APPROVAL,
    )


def run_tests():
    client = TestClient(app)
    passed = 0
    total = 7

    def check(name, condition):
        nonlocal passed
        if condition:
            passed += 1
            print("PASS:", name)
        else:
            print("FAIL:", name)

    with tempfile.TemporaryDirectory() as tmp:
        workspace = Path(tmp).resolve()
        (workspace / "notes.md").write_text(
            "PRIVATE TEST CONTENT",
            encoding="utf-8",
        )

        with patch(
            "app.agent.guarded_executor.WORKSPACE",
            workspace,
        ):
            # 1. 기존 /chat 엔드포인트 보존
            paths = {
                getattr(route, "path", None) for route in app.routes
            }
            check(
                "Existing chat endpoint preserved",
                "/chat" in paths,
            )

            # 2. 새 API 등록
            check(
                "Preview endpoint registered",
                client.post("/agent/preview", json={}).status_code == 422,
            )

            # 3. 없는 파일 거부
            response = client.post(
                "/agent/preview",
                json={"message": "missing.txt 파일 읽어줘"},
            )
            check(
                "Missing file rejected",
                response.json()["status"] == "rejected",
            )

            # 4. 경로 탐색 차단
            response = client.post(
                "/agent/preview",
                json={"message": "../secret.txt 파일 읽어줘"},
            )
            check(
                "Path traversal rejected",
                response.json()["status"] == "rejected",
            )

            # 5. 모호한 명령 차단
            response = client.post(
                "/agent/preview",
                json={"message": "파일 정리해줘"},
            )
            check(
                "Unsupported command blocked",
                response.json()["status"] == "needs_clarification",
            )

            # 6. Ollama 연결 실패 처리
            with patch(
                "app.api.agent_preview.create_validated_plan",
                new_callable=AsyncMock,
                side_effect=ConnectionError("Offline"),
            ):
                response = client.post(
                    "/agent/preview",
                    json={"message": "notes.md 파일 읽어줘"},
                )
                check(
                    "Planner failure handled",
                    response.json()["status"] == "planner_failed",
                )

            # 7. 승인 전 파일 내용 노출 또는 실행 금지
            with patch(
                "app.api.agent_preview.create_validated_plan",
                new_callable=AsyncMock,
                return_value=mock_plan(),
            ):
                response = client.post(
                    "/agent/preview",
                    json={"message": "notes.md 파일 읽어줘"},
                )

                result = response.json()
                check(
                    "Preview does not execute",
                    result["status"]
                    == "awaiting_manual_approval"
                    and result["executed"] is False
                    and "PRIVATE TEST CONTENT"
                    not in str(result),
                )

    print(f"\nRESULT: {passed}/{total}")

    if passed != total:
        raise SystemExit(1)


if __name__ == "__main__":
    run_tests()

