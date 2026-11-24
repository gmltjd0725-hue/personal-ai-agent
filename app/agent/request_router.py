
import argparse
import asyncio
import json


def choose_route(question):
    if not isinstance(question, str) or not question.strip():
        raise ValueError("A nonempty question is required")

    q = question.strip().lower()

    if q.startswith("/github "):
        return "github_code_qa"

    if q.startswith("/agent "):
        return "general_agent"

    github_terms = (
        "github",
        "\uae43\ud5c8\ube0c",
    )
    code_terms = (
        ".py",
        "code",
        "function",
        "\ucf54\ub4dc",
        "\ud568\uc218",
    )

    if any(term in q for term in github_terms):
        if any(term in q for term in code_terms):
            return "github_code_qa"

    return "general_agent"


def clean_question(question):
    q = question.strip()

    for prefix in ("/github ", "/agent "):
        if q.lower().startswith(prefix):
            return q[len(prefix):].strip()

    return q


async def dispatch_question(question, confirm=None):
    route = choose_route(question)
    cleaned = clean_question(question)

    if route == "github_code_qa":
        if confirm is None:
            raise PermissionError(
                "GitHub Q&A requires a confirmation callback"
            )

        from app.agent.github_code_qa import run_question

        result = await run_question(cleaned, confirm)
    else:
        from app.agent.core import run_agent

        result = await run_agent(cleaned)

    return {
        "route": route,
        "result": result,
    }


def _confirm(question, token):
    print("Approval requested:", question, token)
    answer = input("Approve? [y/N]: ").strip().lower()
    return answer in ("y", "yes")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("question", nargs="+")
    parser.add_argument(
        "--run", action="store_true",
        help="Actually execute the chosen agent"
    )
    args = parser.parse_args()
    question = " ".join(args.question)
    route = choose_route(question)

    if not args.run:
        print(json.dumps({
            "route": route,
            "execution": "not_started",
            "question": clean_question(question),
        }, ensure_ascii=False, indent=2))
        return

    result = asyncio.run(
        dispatch_question(question, confirm=_confirm)
    )
    print(json.dumps(
        result, ensure_ascii=False, indent=2, default=str
    ))


if __name__ == "__main__":
    main()
