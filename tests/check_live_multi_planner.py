import asyncio
from app.agent.safe_planner import create_validated_plan


async def main():
    requests = [
        "test.txt 파일 읽어줘",
        "notes.md 파일 읽어줘",
        "report.txt 파일 읽어줘",
    ]

    print("\nLIVE OLLAMA MULTI-FILE CHECK")

    for request in requests:
        try:
            plan = await create_validated_plan(request)

            print("\nREQUEST:", request)
            print("STATUS:", plan.status.value)
            print("OBJECTIVE:", plan.objective)
            print("STEPS:", len(plan.steps))

            for step in plan.steps:
                print("STEP:", step.description)

            # Planning only: no tools are executed.

        except Exception as exc:
            print(
                "LIVE ERROR:",
                type(exc).__name__,
                str(exc),
            )


if __name__ == "__main__":
    asyncio.run(main())
