from app.agent.code_factual_explainer import (
    fetch_sources,
    analyze_sources,
    build_report,
)


def main():
    print("Personal AI Agent - Evidence-Based Code Explanation")
    print("GitHub main의 core.py, memory_agent.py를 읽기 전용 분석")
    print("외부 코드 수정이나 업로드는 하지 않습니다.")

    question = input("\n질문 입력: ").strip()

    if not question or len(question) > 500:
        print("STATUS: rejected")
        return 1

    if not any(
        word in question
        for word in (
            "run_agent",
            "memory_agent.py",
            "core.py",
        )
    ):
        print("STATUS: rejected")
        print("현재는 두 함수 관련 질문만 지원합니다.")
        return 1

    try:
        sources = fetch_sources()
        result = analyze_sources(sources)
        print()
        print(build_report(result))
        print("\nSTATUS: success")
        return 0

    except Exception as exc:
        print("STATUS: failed")
        print("ERROR:", type(exc).__name__, str(exc))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
