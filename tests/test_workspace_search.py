import tempfile
from pathlib import Path
from unittest.mock import patch

from app.agent.workspace_search import (
    parse_global_search,
    search_workspace,
)
from app.search_cli import run_search


passed = 0
total = 9


def check(label, condition):
    global passed

    if condition:
        passed += 1
        print("PASS:", label)
    else:
        print("FAIL:", label)


def raises_value_error(fn):
    try:
        fn()
        return False
    except ValueError:
        return True


def main():
    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp).resolve()

        (ws / "notes.md").write_text(
            "ROS2 topic\nPython\nROS2 node",
            encoding="utf-8",
        )
        (ws / "report.txt").write_text(
            "ROS2 report",
            encoding="utf-8",
        )
        (ws / ".secret.txt").write_text(
            "ROS2 secret",
            encoding="utf-8",
        )
        (ws / "program.exe").write_text(
            "ROS2 binary",
            encoding="utf-8",
        )

        with patch(
            "app.agent.guarded_executor.WORKSPACE",
            ws,
        ):
            check(
                "Natural language search parsed",
                parse_global_search(
                    "전체 파일에서 ROS2 검색해줘"
                ) == "ROS2",
            )

            check(
                "Unsupported request rejected",
                raises_value_error(
                    lambda: parse_global_search(
                        "모든 파일 삭제해줘"
                    )
                ),
            )

            result = search_workspace("ROS2")

            check(
                "Multiple files searched",
                result["scanned_files"] == 2,
            )

            check(
                "Correct match count",
                len(result["matches"]) == 3,
            )

            check(
                "File and line references correct",
                [
                    (m["filename"], m["line"])
                    for m in result["matches"]
                ] == [
                    ("notes.md", 1),
                    ("notes.md", 3),
                    ("report.txt", 1),
                ],
            )

            check(
                "Hidden and executable files excluded",
                all(
                    m["filename"]
                    not in (".secret.txt", "program.exe")
                    for m in result["matches"]
                ),
            )

            check(
                "Empty keyword rejected",
                raises_value_error(
                    lambda: search_workspace("")
                ),
            )

            with patch(
                "app.search_cli.search_workspace"
            ) as tool:
                response = run_search(
                    "전체 파일에서 ROS2 검색해줘",
                    lambda keyword, token: False,
                )

                check(
                    "Approval rejection prevents execution",
                    response["status"] == "denied"
                    and tool.call_count == 0,
                )

            response = run_search(
                "전체 파일에서 ROS2 검색해줘",
                lambda keyword, token: True,
            )

            check(
                "Approved search executes",
                response["status"] == "success"
                and len(
                    response["result"]["matches"]
                ) == 3,
            )

    print(f"\nRESULT: {passed}/{total}")

    if passed != total:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
