import json
import subprocess
from unittest.mock import patch

from app.agent.github_reader import (
    REPOSITORY,
    parse_request,
    fetch_repository,
    run_request,
)


passed = 0
total = 9


def check(name, condition):
    global passed
    if condition:
        passed += 1
        print("PASS:", name)
    else:
        print("FAIL:", name)


def raises(exception, action):
    try:
        action()
        return False
    except exception:
        return True


def fake_process(returncode=0, stdout=None):
    if stdout is None:
        stdout = json.dumps({
            "name": "personal-ai-agent",
            "visibility": "PRIVATE",
            "defaultBranchRef": {"name": "main"},
            "url": "https://github.com/gmltjd0725-hue/personal-ai-agent",
        })

    return subprocess.CompletedProcess(
        args=[],
        returncode=returncode,
        stdout=stdout,
        stderr="",
    )


def main():
    check(
        "Natural language parsed",
        parse_request("GitHub 저장소 정보 보여줘")
        == REPOSITORY,
    )

    check(
        "Unsupported command blocked",
        raises(
            ValueError,
            lambda: parse_request("GitHub 저장소 삭제해줘"),
        ),
    )

    check(
        "Different repository blocked",
        raises(
            PermissionError,
            lambda: fetch_repository("other/repository", "gh"),
        ),
    )

    with patch(
        "app.agent.github_reader.fetch_repository"
    ) as tool:
        result = run_request(
            "GitHub 저장소 정보 보여줘",
            lambda repo, token: False,
        )

        check(
            "Approval rejection blocks execution",
            result["status"] == "denied"
            and tool.call_count == 0,
        )

    with patch(
        "app.agent.github_reader.subprocess.run",
        return_value=fake_process(),
    ) as process:
        info = fetch_repository(REPOSITORY, "gh")

        check(
            "Repository metadata parsed",
            info["name"] == "personal-ai-agent"
            and info["visibility"] == "PRIVATE"
            and info["branch"] == "main",
        )

        command = process.call_args.args[0]

        check(
            "Read-only CLI command enforced",
            command[:4] == [
                "gh",
                "repo",
                "view",
                REPOSITORY,
            ]
            and process.call_args.kwargs["shell"] is False,
        )

    with patch(
        "app.agent.github_reader.subprocess.run",
        return_value=fake_process(returncode=1),
    ):
        check(
            "GitHub CLI failure handled",
            raises(
                RuntimeError,
                lambda: fetch_repository(REPOSITORY, "gh"),
            ),
        )

    with patch(
        "app.agent.github_reader.subprocess.run",
        return_value=fake_process(stdout="INVALID_JSON"),
    ):
        check(
            "Invalid response rejected",
            raises(
                json.JSONDecodeError,
                lambda: fetch_repository(REPOSITORY, "gh"),
            ),
        )

    with patch(
        "app.agent.github_reader.subprocess.run",
        side_effect=subprocess.TimeoutExpired("gh", 25),
    ):
        check(
            "Command timeout enforced",
            raises(
                subprocess.TimeoutExpired,
                lambda: fetch_repository(REPOSITORY, "gh"),
            ),
        )

    print(f"\nRESULT: {passed}/{total}")

    if passed != total:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
