
"""Conservative evidence audit for Python source code."""
import ast
import re

INLINE = re.compile(r"(?<!`)`([^`\n]+)`(?!`)")
CITATION = re.compile(r"(?<![\w\]\)])\[(\d+)\]")


def audit_answer(answer, sources, evidence):
    if not isinstance(answer, str):
        raise TypeError("answer must be str")
    if not isinstance(sources, dict):
        raise TypeError("sources must be dict")
    if not isinstance(evidence, list):
        raise TypeError("evidence must be list")

    expressions = {}
    # FUNCTION_DEFINITION_AUDIT_V1
    definitions = {}
    parse_errors = []
    parsed_files = 0

    for path, source in sorted(sources.items()):
        if not isinstance(path, str) or not path.endswith(".py"):
            continue

        try:
            if isinstance(source, bytes):
                source = source.decode("utf-8-sig")
            tree = ast.parse(source)
        except (SyntaxError, UnicodeError, TypeError, ValueError):
            parse_errors.append(path)
            continue

        parsed_files += 1

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                definitions.setdefault(node.name, []).append({
                    "file": path,
                    "line": node.lineno,
                })

            if isinstance(node, ast.expr):
                key = ast.dump(node, include_attributes=False)
                expressions.setdefault(key, []).append({
                    "file": path,
                    "line": getattr(node, "lineno", None)
                })

    findings = []
    seen = set()

    for match in INLINE.finditer(answer):
        expression = match.group(1).strip()

        if expression in seen:
            continue
        seen.add(expression)

        try:
            node = ast.parse(expression, mode="eval").body
        except (SyntaxError, ValueError, TypeError):
            continue

        if not isinstance(
            node, (ast.Call, ast.Subscript, ast.Attribute)
        ):
            continue

        key = ast.dump(node, include_attributes=False)
        locations = expressions.get(key, [])

        definition_locations = []
        if (
            not locations
            and isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
        ):
            definition_locations = definitions.get(node.func.id, [])

        if locations:
            status = "source_expression_found"
            note = "Matching call expression found in source"
        elif definition_locations:
            status = "source_function_definition_found"
            note = (
                "Function definition found; "
                "matching invocation not established"
            )
        else:
            status = "source_expression_not_found"
            note = "No matching expression or function definition found"

        findings.append({
            "expression": expression,
            "status": status,
            "locations": (locations or definition_locations)[:10],
            "verification_note": note,
        })

    valid_ids = {
        item.get("id")
        for item in evidence
        if isinstance(item, dict)
    }

    citations = [
        int(value)
        for value in CITATION.findall(answer)
    ]

    missing = [
        item for item in findings
        if item["status"] == "source_expression_not_found"
    ]

    return {
        "review_status": "review_required",
        "semantic_truth_verified": False,
        "indexed_files": parsed_files,
        "source_parse_errors": parse_errors,
        "unknown_citation_ids": sorted(
            set(citations) - valid_ids
        ),
        "expressions_reviewed": len(findings),
        "expressions_needing_review": len(missing),
        "findings": findings,
        "scope": "AST syntax matching only; not semantic proof"
    }
