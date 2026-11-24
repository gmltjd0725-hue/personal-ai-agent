import asyncio
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

from app.agent.workspace_inspector import (
    summarize_file,
)


async def main():
    with tempfile.TemporaryDirectory() as tmp:
        workspace = Path(tmp).resolve()

        (workspace / "sample.md").write_text(
            "ROS2 uses nodes for communication.\n"
            "Topics support publish-subscribe messaging.\n"
            "This document is about ROS2 architecture.\n",
            encoding="utf-8",
        )

        with patch(
            "app.agent.guarded_executor.WORKSPACE",
            workspace,
        ):
            start = time.perf_counter()

            try:
                result = await summarize_file("sample.md")
            except Exception as exc:
                print(
                    "LIVE RESULT: FAILED",
                    type(exc).__name__,
                    str(exc),
                )
                raise SystemExit(1)

            elapsed_ms = (
                time.perf_counter() - start
            ) * 1000

            print("LIVE SUMMARY:", result)
            print(
                "LIVE LATENCY MS:",
                round(elapsed_ms, 1),
            )

            if isinstance(result, str) and result.strip():
                print("LIVE RESULT: PASS")
            else:
                print("LIVE RESULT: FAILED")
                raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
