import base64
from unittest.mock import patch

from app.agent.github_code_search import (
    parse_request,
    list_python_files,
    read_blob,
    search_code,
    run_request,
)


passed = 0
total = 8

SHA1 = "a" * 40
SHA2 = "b" * 40


def check(name, condition):
    global passed

    if condition:
        passed += 1
        print("PASS:", name)
    else:
        print("FAIL:", name)


def raises(exc, fn):
    try:
        fn()
        return False
    except exc:
        return True


def mock_tree(endpoint):
    if "/git/trees/" in endpoint:
        return {
            "truncated": False,
            "tree": [
                {
                    "path": "app/agent/core.py",
                    "sha": SHA1,
                    "type": "blob",
                    "size": 120,
                },
                {
                    "path": "app/tools/registry.py",
                    "sha": SHA2,
                    "type": "blob",
                    "size": 120,
                },
                {
                    "path": ".env",
                    "sha": "c" * 40,
                    "type": "blob",
                    "size": 10,
                },
            ],
        }

    if endpoint.endswith(SHA1):
        source = "def run_agent():\n    return 'OK'"
    elif endpoint.endswith(SHA2):
        source = "def register_tool():\n    pass"
    else:
        raise ValueError("Unexpected endpoint")

    return {
        "encoding": "base64",
        "content": base64.b64encode(
            source.encode()
        ).decode(),
    }


def main():
    check(
        "Search request parsed",
        parse_request(
            "GitHub 코드에서 run_agent 검색해줘"
        ) == "run_agent",
    )

    check(
        "Unsafe request rejected",
        raises(
            ValueError,
            lambda: parse_request(
                "GitHub 코드 삭제해줘"
            ),
        ),
    )

    with patch(
        "app.agent.github_code_search.api_get",
        side_effect=mock_tree,
    ):
        files = list_python_files()

        check(
            "Python source files identified",
            len(files) == 2,
        )

        check(
            "Hidden files excluded",
            all(
                ".env" not in path
                for path, sha in files
            ),
        )

        check(
            "GitHub blob decoded",
            "run_agent" in read_blob(SHA1),
        )

        result = search_code("run_agent")

        check(
            "Function located with file and line",
            result["matches"][0]["file"]
            == "app/agent/core.py"
            and result["matches"][0]["line"] == 1,
        )

    with patch(
        "app.agent.github_code_search.search_code"
    ) as tool:
        result = run_request(
            "GitHub 코드에서 run_agent 검색해줘",
            lambda keyword, token: False,
        )

        check(
            "Approval denial blocks access",
            result["status"] == "denied"
            and tool.call_count == 0,
        )

    check(
        "Invalid blob SHA blocked",
        raises(
            PermissionError,
            lambda: read_blob("../secret"),
        ),
    )

    print(f"\nRESULT: {passed}/{total}")

    if passed != total:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
