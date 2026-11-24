
import ast
import re

from app.agent.code_fact_extractor import extract_function_facts


def build_source_fact_report(question, sources):
    if isinstance(question, str):
        query = question
    else:
        query = getattr(question, "question", "")

    if not isinstance(query, str) or not isinstance(sources, dict):
        return ""

    blocks = []

    for path, source in sorted(sources.items()):
        if not isinstance(path, str) or not path.endswith(".py"):
            continue

        if not isinstance(source, str):
            continue

        try:
            tree = ast.parse(source, filename=path)
        except (SyntaxError, ValueError, TypeError):
            continue

        names = [
            node.name
            for node in tree.body
            if isinstance(
                node, (ast.FunctionDef, ast.AsyncFunctionDef)
            )
            and re.search(
                r"(?<!\w)" + re.escape(node.name) + r"(?!\w)",
                query
            )
        ]

        for name in names:
            facts = extract_function_facts(source, name, path)

            if facts.get("status") != "analyzed":
                continue

            entries = [
                f"{path}:{facts['definition_line']} - {name}()",
                "Function type: " + (
                    "async" if facts["is_async"] else "regular"
                ),
            ]

            for item in facts["calls"][:12]:
                entries.append(
                    f"CALL {path}:{item['line']} "
                    f"{item['expression']}"
                )

            for item in facts["conditions"][:6]:
                expr = item["condition"].replace("\n", " ")[:140]
                entries.append(
                    f"CONDITION {path}:{item['line']} {expr}"
                )

            for item in facts["returns"][:6]:
                expr = item["expression"].replace("\n", " ")[:240]
                entries.append(
                    f"RETURN {path}:{item['line']} {expr}"
                )

            blocks.append("\n".join(entries))

            if len(blocks) >= 2:
                break

        if len(blocks) >= 2:
            break

    if not blocks:
        return ""

    return (
        "[SOURCE FACTS - REMOTE GITHUB]\n"
        "Extracted directly from fetched source using AST.\n"
        "These are static code expressions, not proof of runtime "
        "behavior or correctness of the AI explanation.\n\n"
        + "\n\n".join(blocks)
    )
