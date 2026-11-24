import base64
import hashlib
import json
import subprocess
import sys
import uuid

from datetime import datetime, timezone
from pathlib import Path, PurePosixPath


REPOSITORY = "gmltjd0725-hue/personal-ai-agent"
BRANCH = "main"
OUTPUT_ROOT = Path("data/source_snapshots")


def gh_json(endpoint):
    completed = subprocess.run(
        ["gh", "api", endpoint],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=90,
        check=False,
    )

    if completed.returncode != 0:
        raise RuntimeError(
            f"GitHub API 실패: {endpoint}\n"
            f"{completed.stderr.strip()}"
        )

    return json.loads(completed.stdout)


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def git_blob_sha(data):
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


def validate_path(path):
    candidate = PurePosixPath(path)

    if (
        not path
        or candidate.is_absolute()
        or "\\" in path
        or any(part in ("", ".", "..") for part in path.split("/"))
        or not path.endswith(".py")
    ):
        raise ValueError(f"안전하지 않은 Python 경로: {path}")

    return candidate


def decode_blob(blob):
    if blob.get("encoding") != "base64":
        raise ValueError("지원하지 않는 GitHub Blob 인코딩")

    content = "".join(blob.get("content", "").split())

    return base64.b64decode(
        content,
        validate=True
    )


def collect_tree(repo=REPOSITORY, branch=BRANCH):
    commit = gh_json(
        f"repos/{repo}/commits/{branch}"
    )

    commit_sha = commit["sha"]
    tree_sha = commit["commit"]["tree"]["sha"]

    tree = gh_json(
        f"repos/{repo}/git/trees/{tree_sha}?recursive=1"
    )

    if tree.get("truncated"):
        raise RuntimeError(
            "GitHub Tree 응답이 잘렸습니다. "
            "전체 파일 목록을 확인할 수 없습니다."
        )

    entries = [
        entry for entry in tree["tree"]
        if entry.get("path", "").endswith(".py")
    ]

    if not entries:
        raise RuntimeError("Python 파일이 발견되지 않았습니다.")

    return commit_sha, tree_sha, sorted(
        entries,
        key=lambda item: item["path"]
    )


def save_verified_file(root, entry, blob):
    path = entry["path"]
    relative = validate_path(path)

    if entry.get("type") != "blob":
        raise ValueError("일반 Git Blob 파일이 아닙니다.")

    if entry.get("mode") == "120000":
        raise ValueError("심볼릭 링크는 저장하지 않습니다.")

    data = decode_blob(blob)
    expected_sha = entry["sha"]

    if blob.get("sha") != expected_sha:
        raise ValueError("Tree와 Blob의 SHA가 일치하지 않습니다.")

    if git_blob_sha(data) != expected_sha:
        raise ValueError("Git Blob SHA 검증 실패")

    # 코드의 바이트를 변경하지 않고 그대로 저장
    destination = root.joinpath(*relative.parts)
    destination.parent.mkdir(parents=True, exist_ok=True)

    with destination.open("xb") as file:
        file.write(data)

    saved = destination.read_bytes()

    if saved != data:
        raise ValueError("저장된 원본 코드가 변경되었습니다.")

    if sha256_bytes(saved) != sha256_bytes(data):
        raise ValueError("SHA-256 검증 실패")

    return {
        "path": path,
        "status": "verified",
        "bytes": len(data),
        "sha256": sha256_bytes(data),
        "git_blob_sha": expected_sha,
        "line_count": len(data.splitlines()),
    }


def build_snapshot(
    repo=REPOSITORY,
    branch=BRANCH,
    output_root=OUTPUT_ROOT
):
    # 먼저 전체 목록 확보. 실패하면 완료로 처리하지 않음.
    commit_sha, tree_sha, entries = collect_tree(
        repo,
        branch
    )

    timestamp = datetime.now(timezone.utc).strftime(
        "%Y%m%d_%H%M%S"
    )

    snapshot_id = (
        f"step36_{timestamp}_{uuid.uuid4().hex[:8]}"
    )

    root = output_root / snapshot_id
    source_root = root / "source"
    source_root.mkdir(parents=True, exist_ok=False)

    report = {
        "repository": repo,
        "branch": branch,
        "commit_sha": commit_sha,
        "tree_sha": tree_sha,
        "snapshot_id": snapshot_id,
        "snapshot_path": str(root.resolve()),
        "total_python_files": len(entries),
        "verified_files": 0,
        "failed_files": 0,
        "status": "running",
        "files": [],
    }

    for index, entry in enumerate(entries, start=1):
        path = entry["path"]

        print(
            f"[{index}/{len(entries)}] {path}",
            flush=True
        )

        try:
            blob = gh_json(
                f"repos/{repo}/git/blobs/{entry['sha']}"
            )

            result = save_verified_file(
                source_root,
                entry,
                blob
            )

            report["verified_files"] += 1

        except Exception as error:
            result = {
                "path": path,
                "status": "failed",
                "error": str(error),
            }

            report["failed_files"] += 1

        report["files"].append(result)

    expected = report["total_python_files"]
    verified = report["verified_files"]
    failed = report["failed_files"]

    report["status"] = (
        "success"
        if verified == expected and failed == 0
        else "partial"
    )

    report_path = root / "manifest.json"

    report_path.write_text(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    return report, report_path


def main():
    print("=== STEP 36 LIVE GITHUB SOURCE SNAPSHOT ===")
    print(f"REPOSITORY: {REPOSITORY}")
    print(f"BRANCH: {BRANCH}")
    print("MODE: READ-ONLY GITHUB")
    print()

    try:
        report, path = build_snapshot()
    except Exception as error:
        print("STATUS: failed")
        print("ERROR:", error)
        return 1

    print()
    print("=== VERIFICATION RESULT ===")
    print("COMMIT:", report["commit_sha"])
    print("TOTAL:", report["total_python_files"])
    print("VERIFIED:", report["verified_files"])
    print("FAILED:", report["failed_files"])
    print("STATUS:", report["status"])
    print("MANIFEST:", path.resolve())
    print("SOURCE:", (path.parent / "source").resolve())

    if report["status"] != "success":
        print("STEP 36 INCOMPLETE")
        return 1

    print("SUCCESS: STEP 36 LIVE VERIFIED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
