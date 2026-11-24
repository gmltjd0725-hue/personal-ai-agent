import re
from app.agent.workspace_inspector import (
    list_files,
    safe_file,
)

MAX_FILES = 20
MAX_RESULTS = 30


def parse_global_search(message: str) -> str:
    if not isinstance(message, str):
        raise ValueError("Text request required")

    match = re.fullmatch(
        r"전체 파일에서\s+(.{1,80}?)\s+검색해줘",
        message.strip(),
    )

    if not match:
        raise ValueError("Unsupported search command")

    keyword = match.group(1).strip()

    if not keyword:
        raise ValueError("Empty search keyword")

    return keyword


def search_workspace(keyword: str) -> dict:
    if (
        not isinstance(keyword, str)
        or not keyword.strip()
        or len(keyword) > 80
    ):
        raise ValueError("Invalid keyword")

    keyword = keyword.strip()
    all_files = list_files()
    selected = all_files[:MAX_FILES]
    matches = []
    result_limit_hit = False

    for filename in selected:
        # Revalidate each file immediately before reading.
        target = safe_file(filename)
        content = target.read_text(encoding="utf-8-sig")

        for line_no, line in enumerate(
            content.splitlines(), start=1
        ):
            if keyword.casefold() in line.casefold():
                matches.append({
                    "filename": filename,
                    "line": line_no,
                    "text": line[:240],
                })

                if len(matches) == MAX_RESULTS:
                    result_limit_hit = True
                    break

        if result_limit_hit:
            break

    return {
        "keyword": keyword,
        "scanned_files": len(selected),
        "total_eligible_files": len(all_files),
        "matches": matches,
        "truncated": (
            len(all_files) > MAX_FILES or result_limit_hit
        ),
    }
