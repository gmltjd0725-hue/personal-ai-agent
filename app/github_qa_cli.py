import asyncio

from app.agent.github_code_qa import (
    run_question,
    interactive_confirm,
)


def main():
    print("\nPersonal AI Agent - GitHub Code Q&A")
    print("함수 이름과 관련 파일명을 포함해 질문하세요.")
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
            run_question(
                message,
                interactive_confirm,
            )
        )

        print("\nSTATUS:", result["status"])

        if result["status"] == "success":
            print("\n=== AI 코드 분석 (검토 필요) ===")
            print(result["answer"])

            print("\n=== 실제 GitHub 코드 근거 ===")

            for item in result["search"]["evidence"]:
                print(
                    f"[{item['id']}] "
                    f"{item['file']}:"
                    f"{item['start_line']}-"
                    f"{item['end_line']}"
                )

                print(item["excerpt"])
                print()

            verification = result["verification"]

            print(
                "인용 상태:",
                verification["citation_status"],
            )
            print(
                "존재하지 않는 인용:",
                verification["invalid_ids"],
            )
            print(
                "검사 파일:",
                result["search"]["files_scanned"],
            )
            print(
                "검색 범위 제한:",
                result["search"]["truncated"],
            )
            print(
                "처리 시간(ms):",
                result["elapsed_ms"],
            )
            print(
                "주의: 인용 번호 검사는 사실 정확성"
                " 보증이 아닙니다."
            )

        elif result["status"] == "no_evidence":
            print("관련 코드를 찾지 못했습니다.")
            print(
                "검사 파일:",
                result["search"]["files_scanned"],
            )

        elif result["status"] == "rejected":
            print(
                "함수명 또는 .py 파일명을 포함해 질문하세요."
            )

        elif result["status"] == "failed":
            print("ERROR:", result["error"])


if __name__ == "__main__":
    main()
