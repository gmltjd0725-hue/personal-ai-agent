import hmac
import json
import secrets
import shutil
import subprocess
from pathlib import Path

REPOSITORY = "gmltjd0725-hue/personal-ai-agent"


def find_gh():
    executable = shutil.which("gh")

    if executable:
        return executable

    candidates = [
        Path("C:/Program Files/GitHub CLI/gh.exe"),
        Path.home() / "AppData/Local/Programs/GitHub CLI/gh.exe",
    ]

    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)

    raise FileNotFoundError("GitHub CLI not found")


def parse_request(message):
    if not isinstance(message, str):
        raise ValueError("Invalid request")

    accepted = {
        "GitHub 저장소 정보 보여줘",
        "GitHub 저장소 확인해줘",
    }

    if message.strip() not in accepted:
        raise ValueError("Unsupported GitHub request")

    return REPOSITORY


def fetch_repository(repo, gh=None):
    if repo != REPOSITORY:
        raise PermissionError("Repository not allowed")

    executable = gh or find_gh()

    command = [
        executable,
        "repo",
        "view",
        REPOSITORY,
        "--json",
        "name,visibility,defaultBranchRef,url",
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=25,
        shell=False,
    )

    if result.returncode != 0:
        raise RuntimeError("GitHub CLI request failed")

    data = json.loads(result.stdout)

    if not isinstance(data, dict):
        raise ValueError("Invalid GitHub response")

    branch = data.get("defaultBranchRef") or {}

    if not isinstance(branch, dict):
        raise ValueError("Invalid branch information")

    return {
        "name": data.get("name"),
        "visibility": data.get("visibility"),
        "branch": branch.get("name"),
        "url": data.get("url"),
    }


def run_request(message, confirm):
    try:
        repo = parse_request(message)
    except (ValueError, TypeError):
        return {"status": "rejected"}

    token = "APPROVE " + secrets.token_hex(6)

    if not confirm(repo, token):
        return {"status": "denied"}

    try:
        info = fetch_repository(repo)

        return {
            "status": "success",
            "repository": info,
        }
    except Exception as exc:
        return {
            "status": "failed",
            "error": type(exc).__name__,
        }


def interactive_confirm(repo, token):
    print("\n=== GitHub 접근 승인 ===")
    print("작업: 저장소 정보 조회 (읽기 전용)")
    print("저장소:", repo)
    print("수정·삭제·업로드: 허용하지 않음")
    print("승인 문구:", token)

    answer = input("승인 문구 입력: ").strip()

    return hmac.compare_digest(answer, token)


def main():
    result = run_request(
        "GitHub 저장소 정보 보여줘",
        interactive_confirm,
    )

    print("\nSTATUS:", result["status"])

    if result["status"] == "success":
        repo = result["repository"]
        print("NAME:", repo["name"])
        print("VISIBILITY:", repo["visibility"])
        print("DEFAULT BRANCH:", repo["branch"])
        print("URL:", repo["url"])

    elif result["status"] == "failed":
        print("ERROR:", result["error"])

    return result["status"] == "success"


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
