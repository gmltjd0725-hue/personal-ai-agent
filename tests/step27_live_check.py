import asyncio
import time

from app.agent.workspace_search import search_workspace
from app.agent.search_summary import summarize_matches


async def main():
    search = search_workspace("ROS2")
    matches = search["matches"][:12]

    print("LIVE MATCHES:", len(matches))

    if not matches:
        print("LIVE RESULT: NO MATCHES")
        raise SystemExit(1)

    start = time.perf_counter()

    try:
        summary = await summarize_matches("ROS2", matches)
    except Exception as exc:
        print("LIVE RESULT: FAILED")
        print("ERROR:", type(exc).__name__, str(exc))
        raise SystemExit(1)

    print("LIVE SUMMARY:", summary)
    print(
        "LIVE LATENCY MS:",
        round((time.perf_counter() - start) * 1000, 1),
    )
    print("LIVE RESULT: PASS")


if __name__ == "__main__":
    asyncio.run(main())
