import hashlib
import hmac
import json
import secrets

from app.agent.workspace_search import (
    parse_global_search,
    search_workspace,
)


def create_confirmation(keyword):
    scope = json.dumps(
        {
            "operation": "search_workspace",
            "keyword": keyword,
            "nonce": secrets.token_hex(16),
        },
        ensure_ascii=False,
        sort_keys=True,
    )

    digest = hashlib.sha256(
        scope.encode("utf-8")
    ).hexdigest()[:12]

    return "APPROVE " + digest


def run_search(message, confirm):
    try:
        keyword = parse_global_search(message)
    except (ValueError, TypeError):
        return {"status": "rejected"}

    confirmation = create_confirmation(keyword)

    if not confirm(keyword, confirmation):
        return {"status": "denied", "executed": False}

    try:
        result = search_workspace(keyword)

        return {
            "status": "success",
            "executed": True,
            "result": result,
        }
    except Exception as exc:
        return {
            "status": "failed",
            "error": type(exc).__name__,
        }


def interactive_confirm(keyword, token):
    print("\n=== 전체 파일 검색 승인 ===")
    print("검색어:", keyword)
    print("대상: 작업 폴더 내부의 허용된 텍스트 파일")
    print("승인 문구:", token)

    answer = input("승인 문구 입력: ").strip()
    return hmac.compare_digest(answer, token)


def main():
    print("\nPersonal AI Agent - Workspace Search")
    print("예시: 전체 파일에서 ROS2 검색해줘")
    print("종료: exit")

    while True:
        try:
            message = input("\nAI Agent > ").strip()
        except (EOFError, KeyboardInterrupt):
            break

        if message.lower() in ("exit", "quit"):
            break

        if not message:
            continue

        response = run_search(
            message, interactive_confirm
        )

        print("STATUS:", response["status"])

        if response["status"] == "success":
            result = response["result"]

            for match in result["matches"]:
                print(
                    f"{match['filename']}:{match['line']}"
                    f" | {match['text']}"
                )

            print(
                "검색 결과:",
                len(result["matches"]),
                "건"
            )
            print(
                "검사 파일:",
                result["scanned_files"]
            )
            print(
                "검색 제한 도달:",
                result["truncated"]
            )


if __name__ == "__main__":
    main()
