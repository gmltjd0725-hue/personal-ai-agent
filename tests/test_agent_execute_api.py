import os
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.agent.task_plan import (
    TaskPlan,
    TaskStep,
    PlanStatus,
)


SECRET = "TEST_ONLY_LOCAL_APPROVAL_KEY_1234567890"
client = TestClient(app)

passed = 0
total = 8


def check(name, condition):
    global passed
    if condition:
        passed += 1
        print("PASS:", name)
    else:
        print("FAIL:", name)


def model_plan():
    return TaskPlan(
        user_request="notes.md 파일 읽어줘",
        objective="Read notes.md",
        steps=[
            TaskStep(
                step_id=1,
                description="Read notes.md",
                requires_approval=True,
            )
        ],
        status=PlanStatus.AWAITING_APPROVAL,
    )


def prepare():
    with patch(
        "app.api.agent_preview.create_validated_plan",
        new_callable=AsyncMock,
        return_value=model_plan(),
    ):
        return client.post(
            "/agent/prepare",
            json={"message": "notes.md 파일 읽어줘"},
        )


def approve(task, key=SECRET, confirmation=None):
    return client.post(
        "/agent/approve-execute",
        headers={"X-Agent-Approval-Key": key},
        json={
            "task_id": task["task_id"],
            "confirmation": (
                confirmation
                if confirmation is not None
                else task["confirmation"]
            ),
        },
    )


def main():
    with tempfile.TemporaryDirectory() as tmp:
        workspace = Path(tmp).resolve()
        (workspace / "notes.md").write_text(
            "STEP19 TEST CONTENT",
            encoding="utf-8",
        )

        with patch(
            "app.agent.guarded_executor.WORKSPACE",
            workspace,
        ), patch.dict(
            os.environ,
            {"AGENT_APPROVAL_KEY": SECRET},
        ):
            # 1. API registration
            paths = {
                getattr(r, "path", None)
                for r in app.routes
            }
            # Actual HTTP request is used because this
            # FastAPI environment wraps included routers.
            response = client.post("/agent/prepare", json={})
            check(
                "Prepare API registered",
                response.status_code == 422,
            )

            # 2. Invalid filename rejected
            response = client.post(
                "/agent/prepare",
                json={
                    "message": "../secret.txt 파일 읽어줘"
                },
            )
            check(
                "Path traversal rejected",
                response.json().get("status") == "rejected",
            )

            # 3. Prepare does not read file
            response = prepare()
            task = response.json()
            check(
                "Prepare requires approval",
                response.status_code == 200
                and task.get("status") == "awaiting_approval"
                and task.get("executed") is False
                and "STEP19 TEST CONTENT" not in str(task),
            )

            # 4. No credentials
            response = client.post(
                "/agent/approve-execute",
                json={
                    "task_id": task["task_id"],
                    "confirmation": task["confirmation"],
                },
            )
            check(
                "Missing credentials blocked",
                response.status_code == 403,
            )

            # 5. Wrong credentials
            response = approve(task, key="wrong-key")
            check(
                "Wrong credentials blocked",
                response.status_code == 403,
            )

            # 6. Wrong approval text
            response = approve(
                task,
                confirmation="NO",
            )
            check(
                "Wrong confirmation blocked",
                response.status_code == 403,
            )

            # 7. Approved read
            response = approve(task)
            result = response.json()
            check(
                "Approved file read succeeds",
                response.status_code == 200
                and result.get("status") == "success"
                and result.get("output")
                == "STEP19 TEST CONTENT",
            )

            # 8. One-time token cannot be reused
            response = approve(task)
            check(
                "Approval replay blocked",
                response.status_code == 404,
            )

    print(f"\nRESULT: {passed}/{total}")

    if passed != total:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
