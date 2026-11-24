import asyncio

from app.agent.safe_planner import create_validated_plan


async def main():
    message = (
        "step23_demo_a.txt, step23_demo_b.md "
        "파일 순서대로 읽어줘"
    )

    try:
        plan = await create_validated_plan(message)

        print("LIVE STATUS:", plan.status.value)
        print("LIVE OBJECTIVE:", plan.objective)
        print("LIVE STEPS:", len(plan.steps))

        if (
            plan.status.value == "awaiting_approval"
            and len(plan.steps) > 0
        ):
            print("LIVE RESULT: PASS")
        else:
            print("LIVE RESULT: NEEDS IMPROVEMENT")
            raise SystemExit(1)

    except Exception as exc:
        print(
            "LIVE ERROR:",
            type(exc).__name__,
            str(exc),
        )
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
