import asyncio
import os
import secrets

from fastapi.testclient import TestClient

from app.main import app
from app.agent.safe_planner import create_validated_plan
from app.agent.task_plan import PlanStatus
from app.agent.multi_step_executor import parse_batch_request
from app.agent_cli import run_request, interactive_confirm


async def run_ai_request(message, client, key, confirm):
    # Check the original user request before involving AI.
    try:
        filenames = parse_batch_request(message)
    except (ValueError, TypeError):
        return {
            "status": "rejected",
            "reason": "Unsupported or unsafe request",
        }

    # The AI generates an advisory plan.
    try:
        ai_plan = await create_validated_plan(message)
    except Exception as exc:
        return {
            "status": "planner_failed",
            "reason": type(exc).__name__,
        }

    if (
        ai_plan.status != PlanStatus.AWAITING_APPROVAL
        or not ai_plan.steps
    ):
        return {
            "status": "needs_clarification",
            "reason": "AI plan incomplete",
        }

    # Never execute model-generated tool names or arguments.
    # Reconstruct executable actions from the validated user request.
    result = run_request(message, client, key, confirm)

    result["ai_planned"] = True
    result["requested_files"] = filenames

    return result


def main():
    key = os.environ.get("AGENT_APPROVAL_KEY", "")

    if len(key) < 32:
        key = secrets.token_urlsafe(48)
        os.environ["AGENT_APPROVAL_KEY"] = key

    client = TestClient(app)

    print("\nPersonal AI Agent - AI CLI")
    print("Model: Ollama")
    print("Supported: 2-3 workspace text files")
    print("Example: notes.md, report.txt 파일 순서대로 읽어줘")
    print("Exit: exit\n")

    while True:
        try:
            message = input("AI Agent > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n종료합니다.")
            break

        if message.lower() in {"exit", "quit"}:
            break

        if not message:
            continue

        print("\nAI 작업 계획을 확인합니다.")

        try:
            result = asyncio.run(
                run_ai_request(
                    message,
                    client,
                    key,
                    interactive_confirm,
                )
            )

            status = result.get("status")
            print("\nSTATUS:", status)

            if status == "success":
                for item in result["results"]:
                    print(
                        f"\n[{item['step']}] "
                        f"{item['filename']}"
                    )
                    print(item["content"])

                print(
                    "\nCOMPLETED:",
                    result["completed_steps"],
                )
            elif status == "denied":
                print("승인하지 않아 실행하지 않았습니다.")
            else:
                print(
                    "REASON:",
                    result.get(
                        "reason",
                        "요청을 실행할 수 없습니다.",
                    ),
                )

        except Exception as exc:
            print(
                "ERROR:",
                type(exc).__name__,
            )


if __name__ == "__main__":
    main()
