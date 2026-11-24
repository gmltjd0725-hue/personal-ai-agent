import base64
import hmac
import json
import re
import secrets
import subprocess
from urllib.parse import quote

from app.agent.github_reader import (
    REPOSITORY,
    find_gh,
)


BRANCH = "main"
MAX_FILES = 12
MAX_FILE_BYTES = 80000
MAX_MATCHES = 30


def api_get(endpoint):
    if not endpoint.startswith(
        f"repos/{REPOSITORY}/"
    ):
        raise PermissionError("API endpoint not allowed")

    result = subprocess.run(
        [find_gh(), "api", endpoint],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        shell=False,
    )

    if result.returncode != 0:
        raise RuntimeError("GitHub API request failed")

    return json.loads(result.stdout)


def parse_request(message):
    if not isinstance(message, str):
        raise ValueError("Invalid request")

    match = re.fullmatch(
        r"GitHub 코드에서\s+([A-Za-z_][A-Za-z0-9_]{0,79})"
        r"\s+검색해줘",
        message.strip(),
    )

    if not match:
        raise ValueError("Unsupported search request")

    return match.group(1)


def list_python_files():
    tree = api_get(
        f"repos/{REPOSITORY}/git/trees/"
        f"{BRANCH}?recursive=1"
    )

    if tree.get("truncated"):
        raise RuntimeError("GitHub tree is truncated")

    entries = tree.get("tree", [])

    if not isinstance(entries, list):
        raise ValueError("Invalid repository tree")

    files = []

    for item in entries:
        if not isinstance(item, dict):
            continue

        path = item.get("path", "")
        sha = item.get("sha", "")
        size = item.get("size", 0)

        if (
            item.get("type") == "blob"
            and isinstance(path, str)
            and path.endswith(".py")
            and not any(
                part.startswith(".")
                for part in path.split("/")
            )
            and isinstance(sha, str)
            and re.fullmatch(r"[0-9a-f]{40}", sha)
            and type(size) is int
            and 0 <= size <= MAX_FILE_BYTES
        ):
            files.append((path, sha))

    return sorted(files)


def read_blob(sha):
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise PermissionError("Invalid Git blob SHA")

    data = api_get(
        f"repos/{REPOSITORY}/git/blobs/{sha}"
    )

    if data.get("encoding") != "base64":
        raise ValueError("Unsupported blob encoding")

    raw = base64.b64decode(
        data["content"], validate=False
    )

    if len(raw) > MAX_FILE_BYTES:
        raise ValueError("Blob exceeds size limit")

    return raw.decode("utf-8-sig")


def search_code(keyword):
    if not re.fullmatch(
        r"[A-Za-z_][A-Za-z0-9_]{0,79}",
        keyword,
    ):
        raise ValueError("Invalid search keyword")

    files = list_python_files()
    selected = files[:MAX_FILES]
    matches = []

    for path, sha in selected:
        content = read_blob(sha)

        for line_no, line in enumerate(
            content.splitlines(), start=1
        ):
            if keyword.casefold() in line.casefold():
                matches.append({
                    "file": path,
                    "line": line_no,
                    "code": line[:300],
                })

                if len(matches) >= MAX_MATCHES:
                    break

        if len(matches) >= MAX_MATCHES:
            break

    return {
        "repository": REPOSITORY,
        "branch": BRANCH,
        "keyword": keyword,
        "files_scanned": len(selected),
        "total_eligible_files": len(files),
        "matches": matches,
        "truncated": (
            len(files) > MAX_FILES
            or len(matches) >= MAX_MATCHES
        ),
    }


def run_request(message, confirm):
    try:
        keyword = parse_request(message)
    except (ValueError, TypeError):
        return {"status": "rejected"}

    token = "APPROVE " + secrets.token_hex(6)

    if not confirm(keyword, token):
        return {"status": "denied"}

    try:
        return {
            "status": "success",
            "result": search_code(keyword),
        }
    except Exception as exc:
        return {
            "status": "failed",
            "error": type(exc).__name__,
        }


def interactive_confirm(keyword, token):
    print("\n=== GitHub 코드 검색 승인 ===")
    print("저장소:", REPOSITORY)
    print("브랜치:", BRANCH)
    print("검색어:", keyword)
    print("작업: Python 소스코드 읽기 전용")
    print("승인 문구:", token)

    answer = input("승인 문구 입력: ").strip()

    return hmac.compare_digest(answer, token)


def main():
    print("Personal AI Agent - GitHub Code Search")
    print("예시: GitHub 코드에서 run_agent 검색해줘")
    print("종료: exit")

    while True:
        try:
            message = input("\nAI Agent > ").strip()
        except (EOFError, KeyboardInterrupt):
            break

        if message.lower() in ("exit", "quit"):
            break

        if not message:
            continue

        result = run_request(
            message, interactive_confirm
        )

        print("STATUS:", result["status"])

        if result["status"] == "success":
            data = result["result"]

            for item in data["matches"]:
                print(
                    f"{item['file']}:{item['line']}"
                    f" | {item['code']}"
                )

            print("검사 파일:", data["files_scanned"])
            print("검색 건수:", len(data["matches"]))
            print("검색 범위 제한:", data["truncated"])

        elif result["status"] == "failed":
            print("ERROR:", result["error"])


if __name__ == "__main__":
    main()
