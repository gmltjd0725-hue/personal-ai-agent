
import ast


class FunctionInspector(ast.NodeVisitor):
    def __init__(self):
        self.calls = []
        self.returns = []
        self.conditions = []

    def visit_FunctionDef(self, node):
        # Do not attribute nested function bodies to the parent.
        pass

    def visit_AsyncFunctionDef(self, node):
        pass

    def visit_ClassDef(self, node):
        pass

    def visit_Lambda(self, node):
        pass

    def visit_Call(self, node):
        self.calls.append({
            "line": node.lineno,
            "expression": ast.unparse(node.func),
            "call": ast.unparse(node),
        })
        self.generic_visit(node)

    def visit_Return(self, node):
        self.returns.append({
            "line": node.lineno,
            "expression": (
                ast.unparse(node.value)
                if node.value is not None else "None"
            ),
        })
        self.generic_visit(node)

    def visit_If(self, node):
        self.conditions.append({
            "line": node.lineno,
            "condition": ast.unparse(node.test),
        })
        self.generic_visit(node)


def extract_function_facts(source, function_name, path="<source>"):
    tree = ast.parse(source, filename=path)

    matches = [
        node for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == function_name
    ]

    if len(matches) != 1:
        return {
            "status": "not_unique_or_missing",
            "path": path,
            "function": function_name,
            "matches": len(matches),
        }

    function = matches[0]
    inspector = FunctionInspector()

    for statement in function.body:
        inspector.visit(statement)

    return {
        "status": "analyzed",
        "path": path,
        "function": function_name,
        "definition_line": function.lineno,
        "is_async": isinstance(function, ast.AsyncFunctionDef),
        "parameters": [arg.arg for arg in function.args.args],
        "calls": inspector.calls,
        "returns": inspector.returns,
        "conditions": inspector.conditions,
        "scope": (
            "Static source expressions only. "
            "Runtime execution and return values are not proven."
        ),
    }
