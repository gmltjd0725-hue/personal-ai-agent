
import ast
import re

NAME = r"[A-Za-z_]\w*"

PATTERN = re.compile(
    rf"(?P<caller>{NAME})\(\)\s*"
    r"(?:\uD568\uC218)?\s*"
    r"(?:\uAC00|\uC740|\uB294|\uC5D0\uC11C)\s*"
    rf"(?P<target>{NAME})\(\)\s*"
    r"(?:\uD568\uC218)?\s*"
    r"(?:\uB97C|\uC744)?\s*"
    r"(?:\uC9C1\uC811\s*)?"
    r"\uD638\uCD9C"
    r"(?:\uD569\uB2C8\uB2E4|\uD55C\uB2E4|"
    r"\uD574\uC694|\uD568|\uD588|\uD574)"
)

class Collector(ast.NodeVisitor):
    def __init__(self):
        self.calls = set()

    def visit_Call(self, node):
        if isinstance(node.func, ast.Name):
            self.calls.add(node.func.id)
        self.generic_visit(node)

    def visit_FunctionDef(self, node):
        pass

    def visit_AsyncFunctionDef(self, node):
        pass

    def visit_ClassDef(self, node):
        pass

    def visit_Lambda(self, node):
        pass

def audit_natural_claims(answer, sources):
    if not isinstance(answer, str) or not isinstance(sources, dict):
        raise TypeError("Invalid audit input")

    definitions = {}
    edges = set()
    errors = []

    for path, source in sorted(sources.items()):
        if not isinstance(path, str) or not path.endswith(".py"):
            continue
        try:
            if isinstance(source, bytes):
                source = source.decode("utf-8-sig")
            tree = ast.parse(source)
        except (SyntaxError, UnicodeError, TypeError, ValueError):
            errors.append(path)
            continue

        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue

            definitions.setdefault(node.name, set()).add(path)
            collector = Collector()
            for statement in node.body:
                collector.visit(statement)

            for target in collector.calls:
                edges.add((path, node.name, target))

    claims = []
    for match in PATTERN.finditer(answer):
        caller = match.group("caller")
        target = match.group("target")
        caller_files = definitions.get(caller, set())
        target_files = definitions.get(target, set())

        status = "insufficient"

        if len(caller_files) == 1 and len(target_files) == 1:
            caller_file = next(iter(caller_files))
            target_file = next(iter(target_files))
            if (caller_file, caller, target) in edges:
                status = "supported_static"
            elif (target_file, target, caller) in edges:
                status = "reverse_edge_review"

        claims.append({
            "statement": match.group(0),
            "caller": caller,
            "target": target,
            "status": status,
        })

    return {
        "semantic_truth_verified": False,
        "claims_checked": len(claims),
        "supported_static": sum(
            c["status"] == "supported_static" for c in claims
        ),
        "reverse_edge_review": sum(
            c["status"] == "reverse_edge_review" for c in claims
        ),
        "insufficient": sum(
            c["status"] == "insufficient" for c in claims
        ),
        "parse_errors": errors,
        "claims": claims,
    }
