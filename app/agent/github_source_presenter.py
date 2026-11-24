import re
from urllib.parse import quote

FUNC_RE = re.compile(
    r"^([\w./-]+\.py):(\d+) - ([A-Za-z_]\w*)\(\)$"
)
CALL_RE = re.compile(
    r"^CALL ([\w./-]+\.py):(\d+) (.+)$"
)
REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
SHA_RE = re.compile(r"^[0-9a-fA-F]{40}$")


def build_github_report(source_facts, evidence_manifest):
    if not isinstance(source_facts, str):
        raise ValueError("Source facts must be text")
    if not isinstance(evidence_manifest, list):
        raise ValueError("Evidence manifest must be a list")

    lines = source_facts.splitlines()
    definition = None
    calls = []

    for line in lines:
        matched = FUNC_RE.fullmatch(line.strip())
        if matched and definition is None:
            definition = matched.groups()

        matched = CALL_RE.fullmatch(line.strip())
        if matched:
            calls.append(matched.groups())

    if definition is None:
        raise ValueError("No source-derived function definition")

    path, line, function = definition

    item = next(
        (
            x for x in evidence_manifest
            if isinstance(x, dict)
            and x.get("source_type") == "github_code"
            and x.get("location") == path
            and isinstance(x.get("source"), str)
            and REPO_RE.fullmatch(x["source"])
        ),
        None,
    )

    if item is None:
        raise ValueError("No matching GitHub evidence")

    repository = item["source"]
    revision = item.get("revision")

    repo_url = "https://github.com/" + repository

    if isinstance(revision, str) and SHA_RE.fullmatch(revision):
        source_url = (
            repo_url + "/blob/" + revision
            + "/" + quote(path, safe="/")
            + "#L" + line
        )
    else:
        source_url = repo_url

    report = [
        "# AI Agent \u2014 GitHub \ucf54\ub4dc \ubd84\uc11d",
        "",
        "## " + function + "()",
        "",
    ]

    if "Function type: async" in source_facts:
        report.append(
            function + "() \ud568\uc218\ub294 "
            "\ube44\ub3d9\uae30 \ud568\uc218\ub85c "
            "\uc815\uc758\ub418\uc5b4 \uc788\uc2b5\ub2c8\ub2e4."
        )
        report.append("")

    report.append(
        "\uc18c\uc2a4\ucf54\ub4dc\uc5d0\uc11c "
        "\ub2e4\uc74c \ud568\uc218 \ud638\ucd9c\uc744 "
        "\ud655\uc778\ud588\uc2b5\ub2c8\ub2e4."
    )

    for call_path, call_line, expression in calls:
        if call_path == path:
            report.append(
                "- `" + expression + "`: " + call_line
                + "\ud589"
            )

    # GITHUB_KOREAN_FLOW_V2
    conditions = [
        line.strip()
        for line in lines
        if line.strip().startswith("CONDITION " + path + ":")
    ]
    returns = [
        line.strip()
        for line in lines
        if line.strip().startswith("RETURN " + path + ":")
    ]
    expressions = [
        expression
        for call_path, call_line, expression in calls
        if call_path == path
    ]

    has_http = "client.post" in expressions
    has_tool = "execute_tool" in expressions
    has_no_tool_branch = any(
        "not tool_calls" in condition
        for condition in conditions
    )
    has_direct_return = any(
        "assistant_message.get" in item
        and "'tool_used': None" in item
        for item in returns
    )
    has_tool_return = any(
        "final_message.get" in item
        and "executed[0]" in item
        for item in returns
    )

    report.append("")
    report.append("## \uc2e4\ud589 \ud750\ub984")

    if has_http:
        report.append(
            "- \uc18c\uc2a4\ucf54\ub4dc\uc5d0 "
            "`client.post()` \ud638\ucd9c\uc774 \uc788\uc2b5\ub2c8\ub2e4."
        )

    if has_no_tool_branch and has_direct_return:
        report.append(
            "- `tool_calls`\uac00 \uc5c6\ub294 \uacbd\uc6b0 "
            "`assistant_message.get()`\uc73c\ub85c "
            "\uc751\ub2f5\uc744 \uac00\uc838\uc640 "
            "\ubc18\ud658\ud558\ub294 "
            "\ucf54\ub4dc \uacbd\ub85c\uac00 \uc788\uc2b5\ub2c8\ub2e4."
        )

    if has_tool:
        report.append(
            "- \ub3c4\uad6c \uc2e4\ud589 \uad00\ub828 "
            "`execute_tool()` \ud638\ucd9c\uc774 "
            "\uc18c\uc2a4\ucf54\ub4dc\uc5d0 \uc788\uc2b5\ub2c8\ub2e4."
        )

    if has_tool and has_tool_return:
        report.append(
            "- \ub610 \ub2e4\ub978 \ubc18\ud658 \uacbd\ub85c\uc5d0\uc11c "
            "`final_message.get()`\uacfc "
            "`executed[0]`\uc744 \uc0ac\uc6a9\ud569\ub2c8\ub2e4."
        )

    report.append(
        "- \uc774 \uc124\uba85\uc740 \uc815\uc801 "
        "\ucf54\ub4dc \uad6c\uc870\uc5d0 \ud55c\uc815\ub429\ub2c8\ub2e4."
    )
    report.append("")

    report.extend([
        "",
        "## GitHub \uc6d0\ubcf8 \ucf54\ub4dc \ud655\uc778",
        "",
        "- \uc800\uc7a5\uc18c: " + repo_url,
        "- \ud30c\uc77c: `" + path + "`",
        "- \ud568\uc218 \uc815\uc758: " + line + "\ud589",
        "- URL: " + source_url,
        "",
        "## \uac80\uc99d \uacb0\uacfc",
        "",
        "AST \uae30\ubc18 \uc815\uc801 \uad6c\uc870\ub9cc "
        "\ud655\uc778\ud588\uc2b5\ub2c8\ub2e4. "
        "\uc2e4\uc81c \uc2e4\ud589 \uc131\uacf5\uc774\ub098 "
        "AI \uc124\uba85\uc758 \uc804\uccb4 "
        "\uc815\ud655\uc131\uc744 "
        "\uc99d\uba85\ud558\uc9c0\ub294 "
        "\uc54a\uc2b5\ub2c8\ub2e4.",
    ])

    if not (isinstance(revision, str) and SHA_RE.fullmatch(revision)):
        report.append(
            "\ucee4\ubc0b \uc815\ubcf4\uac00 \uc5c6\uc5b4 "
            "\ud2b9\uc815 \ubc84\uc804\uc758 "
            "\ud30c\uc77c \ub9c1\ud06c\ub294 "
            "\uc81c\uacf5\ud558\uc9c0 "
            "\uc54a\uc2b5\ub2c8\ub2e4."
        )


    # VERIFIED_LINE_LINKS_V1
    if isinstance(revision, str) and SHA_RE.fullmatch(revision):
        pinned_base = (
            repo_url + "/blob/" + revision
            + "/" + quote(path, safe="/")
        )

        link_items = []
        seen_lines = set()

        def add_link(number, label):
            number = str(number)
            if number.isdigit() and int(number) > 0:
                if number not in seen_lines:
                    seen_lines.add(number)
                    link_items.append(
                        "- [" + number + "\ud589 - " + label + "]("
                        + pinned_base + "#L" + number + ")"
                    )

        add_link(line, function + "() \ud568\uc218 \uc815\uc758")

        for call_path, call_line, expression in calls:
            if call_path != path:
                continue

            if expression in ("client.post", "execute_tool"):
                add_link(call_line, expression + "()")

        condition_pattern = re.compile(
            r"^CONDITION " + re.escape(path) + r":(\d+) (.+)$"
        )
        return_pattern = re.compile(
            r"^RETURN " + re.escape(path) + r":(\d+) (.+)$"
        )

        for item in lines:
            match = condition_pattern.fullmatch(item.strip())
            if match and "not tool_calls" in match.group(2):
                add_link(
                    match.group(1),
                    "tool_calls \uc870\uac74\ubb38"
                )

            match = return_pattern.fullmatch(item.strip())
            if match:
                add_link(
                    match.group(1),
                    "\ubc18\ud658\ubb38"
                )

        if link_items:
            report.append("")
            report.append(
                "## \uac80\uc99d\ub41c GitHub \ucf54\ub4dc \uc704\uce58"
            )
            report.append("")
            report.extend(link_items)
            report.append("")
            report.append(
                "\ub9c1\ud06c\ub294 \ud574\ub2f9 "
                "\ucee4\ubc0b\uc758 \uc18c\uc2a4 \uc704\uce58\ub97c "
                "\ubcf4\uc5ec\uc8fc\uba70, "
                "\uc2e4\ud589 \uc815\ud655\uc131\uc744 "
                "\ubcf4\uc99d\ud558\uc9c0 \uc54a\uc2b5\ub2c8\ub2e4."
            )

    return "\n".join(report)
