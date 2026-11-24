from app.agent.ast_code_verifier import fetch_and_analyze, format_answer


def main():
    print("Personal AI Agent - AST Code Verification")
    print("Target: GitHub main / core.py / memory_agent.py")
    print("Operation: read-only")

    phrase = "APPROVE GITHUB AST"

    print("승인 문구:", phrase)
    entered = input("승인 문구 입력: ").strip()

    if entered != phrase:
        print("STATUS: denied")
        return

    try:
        result = fetch_and_analyze()
        print(format_answer(result))
        print("STATUS: success")
        print("분석 파일: 2")
        print("확인된 직접 호출:", len(result["calls"]))
    except Exception as exc:
        print("STATUS: failed")
        print("ERROR:", type(exc).__name__, str(exc))


if __name__ == "__main__":
    main()
