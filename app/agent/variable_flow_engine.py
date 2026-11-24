import ast


class VariableVisitor(ast.NodeVisitor):
    """
    함수 내부의 변수 정의/참조 위치 수집.

    분석 대상:
      - 일반 및 복합 대입
      - 함수 인자
      - 반복문 변수
      - 표현식 내부 Name 참조
      - 조건문/반복문/예외 처리의 정적 분기

    실제 런타임 값이나 완전한 reaching-definitions
    결과를 주장하지 않는다.
    """

    def __init__(self, function):
        self.function = function
        self.definitions = []
        self.reads = []
        self.contexts = []

        arguments = [
            *function.args.posonlyargs,
            *function.args.args,
            *function.args.kwonlyargs,
        ]

        if function.args.vararg:
            arguments.append(function.args.vararg)

        if function.args.kwarg:
            arguments.append(function.args.kwarg)

        for argument in arguments:
            self.record(
                argument.arg,
                function.lineno,
                "definition",
                "parameter"
            )

    def record(self, name, line, kind, source):
        entry = {
            "name": name,
            "line": line,
            "source": source,
            "contexts": [
                dict(value) for value in self.contexts
            ],
        }

        if kind == "definition":
            self.definitions.append(entry)
        else:
            self.reads.append(entry)

    def visit_Name(self, node):
        if isinstance(node.ctx, ast.Store):
            self.record(
                node.id, node.lineno,
                "definition", "assignment"
            )

        elif isinstance(node.ctx, ast.Load):
            self.record(
                node.id, node.lineno,
                "read", "expression"
            )

        elif isinstance(node.ctx, ast.Del):
            # 삭제는 일반 대입으로 처리하지 않음.
            pass

    def visit_FunctionDef(self, node):
        # 중첩 함수의 본문은 외부 함수에 귀속하지 않음.
        return

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, node):
        return

    def visit_Lambda(self, node):
        return

    def branch(self, info, statements):
        self.contexts.append(info)
        try:
            for statement in statements:
                self.visit(statement)
        finally:
            self.contexts.pop()

    def visit_If(self, node):
        self.visit(node.test)

        condition = ast.unparse(node.test)

        self.branch(
            {
                "line": node.lineno,
                "condition": condition,
                "branch": "true",
            },
            node.body,
        )

        self.branch(
            {
                "line": node.lineno,
                "condition": condition,
                "branch": "false",
            },
            node.orelse,
        )

    def visit_For(self, node):
        self.visit(node.iter)

        info = {
            "line": node.lineno,
            "condition": ast.unparse(node.iter),
            "branch": "loop_body",
        }

        self.contexts.append(info)
        self.visit(node.target)

        for statement in node.body:
            self.visit(statement)

        self.contexts.pop()

        self.branch(
            {
                "line": node.lineno,
                "condition": ast.unparse(node.iter),
                "branch": "loop_else",
            },
            node.orelse,
        )

    visit_AsyncFor = visit_For

    def visit_While(self, node):
        self.visit(node.test)

        condition = ast.unparse(node.test)

        self.branch(
            {
                "line": node.lineno,
                "condition": condition,
                "branch": "loop_body",
            },
            node.body,
        )

        self.branch(
            {
                "line": node.lineno,
                "condition": condition,
                "branch": "loop_else",
            },
            node.orelse,
        )

    def visit_With(self, node):
        for item in node.items:
            self.visit(item.context_expr)

            if item.optional_vars:
                self.visit(item.optional_vars)

        for statement in node.body:
            self.visit(statement)

    visit_AsyncWith = visit_With

    def visit_Try(self, node):
        self.branch(
            {"line": node.lineno, "branch": "try_body"},
            node.body,
        )

        for handler in node.handlers:
            if handler.type:
                self.visit(handler.type)

            self.contexts.append({
                "line": handler.lineno,
                "branch": "except",
                "exception": (
                    ast.unparse(handler.type)
                    if handler.type else None
                ),
            })

            if handler.name:
                self.record(
                    handler.name, handler.lineno,
                    "definition", "exception_binding"
                )

            for statement in handler.body:
                self.visit(statement)

            self.contexts.pop()

        self.branch(
            {"line": node.lineno, "branch": "try_else"},
            node.orelse,
        )

        self.branch(
            {"line": node.lineno, "branch": "finally"},
            node.finalbody,
        )

    visit_TryStar = visit_Try

    def visit_AugAssign(self, node):
        if isinstance(node.target, ast.Name):
            self.record(
                node.target.id, node.lineno,
                "read", "augmented_assignment"
            )
            self.visit(node.value)
            self.record(
                node.target.id, node.lineno,
                "definition", "augmented_assignment"
            )
        else:
            self.visit(node.target)
            self.visit(node.value)


def compatible(definition, read):
    """
    명백히 상반된 if 분기만 제외한다.
    이 함수의 반환 True는 실제 도달 가능함을 증명하지 않는다.
    """

    defined_branches = {
        item["line"]: item["branch"]
        for item in definition["contexts"]
        if item["branch"] in ("true", "false")
    }

    read_branches = {
        item["line"]: item["branch"]
        for item in read["contexts"]
        if item["branch"] in ("true", "false")
    }

    for line, choice in defined_branches.items():
        if (
            line in read_branches
            and read_branches[line] != choice
        ):
            return False

    return True


def analyze_variable_flows(function):
    visitor = VariableVisitor(function)

    for statement in function.body:
        visitor.visit(statement)

    definitions = visitor.definitions
    reads = visitor.reads

    variables = {}
    flow_links = []

    all_names = sorted({
        item["name"]
        for item in definitions + reads
    })

    for name in all_names:
        assigned = [
            item for item in definitions
            if item["name"] == name
        ]

        referenced = [
            item for item in reads
            if item["name"] == name
        ]

        variables[name] = {
            "assignment_lines": sorted({
                item["line"] for item in assigned
            }),
            "read_lines": sorted({
                item["line"] for item in referenced
            }),
            "definition_events": assigned,
            "read_events": referenced,
            "note": (
                "정적 구문 위치. 모든 실행 경로에서의 "
                "실제 값 또는 출처를 증명하지 않음."
            ),
        }

        for read in referenced:
            candidates = [
                definition
                for definition in assigned
                if definition["line"] <= read["line"]
                and compatible(definition, read)
            ]

            flow_links.append({
                "variable": name,
                "read_line": read["line"],
                "read_contexts": read["contexts"],
                "possible_definition_lines": sorted({
                    item["line"] for item in candidates
                }),
                "status": (
                    "possible_static_sources"
                    if candidates else
                    "source_unresolved"
                ),
            })

    return variables, flow_links
