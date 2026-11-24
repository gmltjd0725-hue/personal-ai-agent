import asyncio

from app.agent.github_verified_qa import run_question


def confirm(question, token):
    print("\n=== GitHub + AST + Ollama 분석 승인 ===")
    print("질문:", question.question)
    print("작업: GitHub 읽기 + 코드 검증 + 로컬 Ollama")
    print("코드 수정 및 업로드: 없음")
    print("승인 문구:", token)
    return input("승인 문구 입력: ").strip() == token


async def main():
    print("Personal AI Agent - Verified GitHub Q&A")
    print("질문은 한 줄로 입력하세요.")

    message = input("\n질문 입력: ").strip()
    result = await run_question(message, confirm)

    print("\nSTATUS:", result["status"])

    if result["status"] in ("success", "partial"):
        facts = result["verified"]

        print("\n=== AST로 확인한 사실 ===")
        print(
            f"{facts['caller']}() "
            f"[{facts['caller_file']}:{facts['call_line']}]"
        )
        print("    ↓ 호출")
        print(
            f"{facts['callee']}() "
            f"[{facts['callee_file']}:"
            f"{facts['definition_line']}]"
        )

        print("\n=== Ollama 설명 ===")
        print(
            result["ai_explanation"]
            or "AI 설명 없음 (검증된 AST 결과만 표시)"
        )
        print("\nNOTE:", result["note"])

        print("\n=== 코드 근거 ===")
        for item in result["evidence"]:
            print(
                f"{item['file']}:"
                f"{item['start']}-{item['end']}"
            )
            print(
                "일부 생략:" if item["truncated"]
                else "함수 범위 출력 완료"
            )

        print(
            "\n총 처리 시간(ms):",
            result["elapsed_ms"],
        )

    elif "error" in result:
        print("ERROR:", result["error"])


if __name__ == "__main__":
    asyncio.run(main())
