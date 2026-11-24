import os
import secrets

from fastapi.testclient import TestClient
from app.main import app


def run_request(message, client, key, confirm):
    headers = {"X-Agent-Approval-Key": key}

    response = client.post(
        "/agent/batch/prepare",
        headers=headers,
        json={"message": message},
    )

    if response.status_code != 200:
        return {
            "status": "error",
            "http_status": response.status_code,
        }

    task = response.json()

    if task.get("status") != "awaiting_approval":
        return task

    # The actual user must approve the shown plan.
    if not confirm(task):
        return {
            "status": "denied",
            "executed": False,
        }

    response = client.post(
        "/agent/batch/approve-execute",
        headers=headers,
        json={
            "task_id": task["task_id"],
            "confirmation": task["confirmation"],
        },
    )

    if response.status_code != 200:
        return {
            "status": "error",
            "http_status": response.status_code,
        }

    return response.json()


def interactive_confirm(task):
    print("\n=== 실행할 작업 계획 ===")

    for index, step in enumerate(task["steps"], start=1):
        print(f"{index}. {step}")

    print("\n승인 대상:", ", ".join(task["filenames"]))
    print("승인 유효시간:", task["expires_in_seconds"], "초")
    print("승인 문구:", task["confirmation"])

    answer = input("\n승인 문구를 정확히 입력하세요: ").strip()

    return secrets.compare_digest(
        answer,
        task["confirmation"],
    )


def main():
    # Local in-process API client. No external server is opened.
    key = os.environ.get("AGENT_APPROVAL_KEY", "")

    if len(key) < 32:
        key = secrets.token_urlsafe(48)
        os.environ["AGENT_APPROVAL_KEY"] = key

    client = TestClient(app)

    print("Personal AI Agent CLI - STEP 23")
    print("지원: 2~3개 파일 순서대로 읽기")
    print("종료: exit")
    print("현재는 로컬 개발용 CLI입니다.\n")

    while True:
        try:
            message = input("AI Agent > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n종료합니다.")
            break

        if message.lower() in {"exit", "quit"}:
            print("종료합니다.")
            break

        if not message:
            continue

        try:
            result = run_request(
                message,
                client,
                key,
                interactive_confirm,
            )

            status = result.get("status")
            print("\n상태:", status)

            if status == "success":
                for item in result["results"]:
                    print(
                        f"\n[{item['step']}] {item['filename']}"
                    )
                    print(item["content"])

                print(
                    "\n완료한 작업:",
                    result["completed_steps"],
                )

            elif status == "denied":
                print("사용자가 승인을 거부했습니다.")

            else:
                print("지원되지 않거나 실행할 수 없는 요청입니다.")

        except Exception as exc:
            print(
                "실행 오류:",
                type(exc).__name__,
            )


if __name__ == "__main__":
    main()
