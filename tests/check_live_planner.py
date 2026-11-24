import asyncio
from app.agent.safe_planner import create_validated_plan

async def main():
    try:
        p = await create_validated_plan("test.txt 파일 읽어줘")
        print("LIVE STATUS:", p.status.value)
        print("LIVE OBJECTIVE:", p.objective)
        print("LIVE STEPS:", len(p.steps))
        print("LIVE QUESTION:", p.clarification_question)
    except Exception as exc:
        print("LIVE PLANNER ERROR:", type(exc).__name__, str(exc))
        raise SystemExit(1)

asyncio.run(main())
