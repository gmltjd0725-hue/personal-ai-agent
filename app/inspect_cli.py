import asyncio
import hashlib
import hmac
import secrets

from app.agent.workspace_inspector import (
    parse_request,
    execute_operation,
)


def approval_token(op):
    nonce = secrets.token_hex(16)

    approved_scope = (
        f"{op.action}|{op.filename}|"
        f"{op.keyword}|{nonce}"
    )

    digest = hashlib.sha256(
        approved_scope.encode("utf-8")
    ).hexdigest()[:12]

    return "APPROVE " + digest


async def run_request(message, confirm):
    try:
        op = parse_request(message)
    except (ValueError, TypeError):
        return {"status": "rejected"}

    # Every operation requires user confirmation.
    token = approval_token(op)

    if not confirm(op, token):
        return {"status": "denied"}

    try:
        result = await execute_operation(op)

        return {
            "status": "success",
            "action": op.action,
            "result": result,
        }

    except Exception as exc:
        return {
            "status": "failed",
            "error": type(exc).__name__,
        }


def interactive_confirm(op, token):
    print("\n=== 승인할 작업 ===")
    print("작업:", op.action)
    print("파일:", op.filename or "작업 폴더")
    print("검색어:", op.keyword or "없음")
    print("승인 문구:", token)

    answer = input("승인 문구 입력: ").strip()

    return hmac.compare_digest(answer, token)


def main():
    print("\nPersonal AI Agent - File Inspector")
    print("지원 명령:")
    print("  파일 목록 보여줘")
    print("  notes.md에서 ROS2 검색해줘")
    print("  notes.md 요약해줘")
    print("종료: exit\n")

    while True:
        try:
            message = input("AI Agent > ").strip()
        except (EOFError, KeyboardInterrupt):
            break

        if message.lower() in {"exit", "quit"}:
            break

        if not message:
            continue

        result = asyncio.run(
            run_request(message, interactive_confirm)
        )

        print("\nSTATUS:", result["status"])

        if result["status"] == "success":
            print("RESULT:", result["result"])
        elif result["status"] == "failed":
            print("ERROR:", result["error"])


if __name__ == "__main__":
    main()
