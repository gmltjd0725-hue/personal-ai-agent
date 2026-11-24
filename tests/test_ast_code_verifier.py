from app.agent.ast_code_verifier import analyze_sources, format_answer


CORE = """
async def run_agent(user_message):
    return {"response": user_message}
"""

MEMORY = """
from app.agent.core import run_agent

async def run_agent_with_memory(user_message):
    result = await run_agent(user_message)
    return result
"""

SOURCES = {
    "app/agent/core.py": CORE,
    "app/agent/memory_agent.py": MEMORY,
}

checks = 0


def verify(name, condition):
    global checks
    if not condition:
        raise AssertionError(name)
    checks += 1
    print("PASS:", name)


def main():
    result = analyze_sources(SOURCES)
    calls = result["calls"]

    verify("Two functions detected", len(result["definitions"]) == 2)
    verify("One direct call detected", len(calls) == 1)

    call = calls[0]

    verify(
        "Correct caller",
        call["caller"] == "run_agent_with_memory"
    )
    verify("Correct callee", call["callee"] == "run_agent")
    verify("Correct call line", call["line"] == 5)
    verify(
        "Correct direction in output",
        "VERIFIED CALL DIRECTION: PASS" in format_answer(result)
    )

    print(f"RESULT: {checks}/6")


if __name__ == "__main__":
    main()
