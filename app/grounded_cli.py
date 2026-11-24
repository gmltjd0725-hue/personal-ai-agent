import asyncio

from app.agent.grounded_answer import (
    run_grounded_query,
    interactive_confirm,
)


def main():
    print("\nPersonal AI Agent - Grounded Answer")
    print("예시: 전체 파일에서 ROS2 검색하고 근거 검증해줘")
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

        result = asyncio.run(
            run_grounded_query(
                message,
                interactive_confirm,
            )
        )

        print("\nSTATUS:", result["status"])

        if result["status"] == "success":
            print("\n=== AI 답변 (사실 검증 필요) ===")
            print(result["ai_answer"])

            print("\n=== 실제 원본 근거 ===")
            for source in result["sources"]:
                print(
                    f"[{source['id']}] "
                    f"{source['filename']}:{source['line']}"
                    f" | {source['text']}"
                )

            verification = result["verification"]

            print("\n=== 검증 결과 ===")
            print(
                "인용 상태:",
                verification["citation_status"]
            )
            print(
                "유효한 인용 번호:",
                verification["cited_ids"]
            )
            print(
                "잘못된 인용 번호:",
                verification["invalid_ids"]
            )
            print("사실 관계 자동 검증: 미완료")
            print("일부 검색 근거 생략:", result["truncated"])
            print("처리 시간(ms):", result["elapsed_ms"])

        elif result["status"] == "no_matches":
            print("검색된 근거가 없습니다.")

        elif result["status"] == "failed":
            print("ERROR:", result["error"])


if __name__ == "__main__":
    main()
