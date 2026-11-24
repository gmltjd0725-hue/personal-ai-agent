import asyncio

from app.agent.grounded_answer import run_grounded_query


async def main():
    result = await run_grounded_query(
        "전체 파일에서 ROS2 검색하고 근거 검증해줘",
        lambda keyword, token: True,
    )

    print("LIVE STATUS:", result["status"])

    if result["status"] != "success":
        print("LIVE RESULT: FAILED")
        raise SystemExit(1)

    print("LIVE SOURCES:", len(result["sources"]))
    print("LIVE AI ANSWER:", result["ai_answer"])
    print(
        "LIVE CITATION STATUS:",
        result["verification"]["citation_status"],
    )
    print(
        "LIVE INVALID CITATIONS:",
        result["verification"]["invalid_ids"],
    )
    print("LIVE LATENCY MS:", result["elapsed_ms"])
    print("LIVE RESULT: PASS")


if __name__ == "__main__":
    asyncio.run(main())
