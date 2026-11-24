
import re

SHA = re.compile(r"^[0-9a-f]{40}$")


def verify_source_revision(sources):
    if not isinstance(sources, dict) or not sources:
        return None

    from app.agent.github_source_snapshot import (
        collect_tree,
        git_blob_sha,
    )

    try:
        commit_sha, tree_sha, entries = collect_tree()
    except (OSError, RuntimeError, ValueError, KeyError, TypeError):
        return None

    if not isinstance(commit_sha, str) or not SHA.fullmatch(commit_sha):
        return None

    if not isinstance(entries, list):
        return None

    indexed = {
        item["path"]: item["sha"]
        for item in entries
        if isinstance(item, dict)
        and item.get("type") == "blob"
        and isinstance(item.get("path"), str)
        and isinstance(item.get("sha"), str)
    }

    for path, content in sources.items():
        if not isinstance(path, str) or not isinstance(content, str):
            return None

        actual = git_blob_sha(content.encode("utf-8"))
        expected = indexed.get(path)

        if expected != actual:
            return None

    return commit_sha


# PER_FILE_GITHUB_REVISION_V2
def verify_source_revisions(sources):
    if not isinstance(sources, dict) or not sources:
        return {}

    from app.agent.github_source_snapshot import (
        collect_tree,
        git_blob_sha,
    )

    try:
        commit_sha, tree_sha, entries = collect_tree()
    except (OSError, RuntimeError, ValueError, KeyError, TypeError):
        return {}

    if not isinstance(commit_sha, str) or not SHA.fullmatch(commit_sha):
        return {}

    if not isinstance(entries, list):
        return {}

    indexed = {
        item["path"]: item["sha"]
        for item in entries
        if isinstance(item, dict)
        and item.get("type") == "blob"
        and isinstance(item.get("path"), str)
        and isinstance(item.get("sha"), str)
    }

    verified = {}

    for path, content in sources.items():
        if not isinstance(path, str) or not isinstance(content, str):
            continue

        actual = git_blob_sha(content.encode("utf-8"))
        expected = indexed.get(path)

        if expected == actual:
            verified[path] = commit_sha

    return verified
