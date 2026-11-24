import ast
import hashlib
import importlib.util
import json
import sys
import uuid

from pathlib import Path, PurePosixPath


STEP37_ROOT = Path("data/code_segments")
OUTPUT_ROOT = Path("data/call_graphs")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def safe_relative(path):
    if (
        not path.endswith(".py")
        or "\\" in path
        or path.startswith("/")
        or any(p in ("", ".", "..") for p in path.split("/"))
    ):
        raise ValueError(f"Unsafe path: {path}")

    return PurePosixPath(path).parts


def module_name(path):
    parts = list(PurePosixPath(path).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def resolve_import(current, is_package, node):
    if node.level == 0:
        return node.module or ""

    package = current if is_package else current.rpartition(".")[0]

    return importlib.util.resolve_name(
        "." * node.level + (node.module or ""),
        package
    )


def load_verified_sources(snapshot, step37_root=STEP37_ROOT):
    snapshot = snapshot.resolve()

    first = json.loads(
        (snapshot / "manifest.json").read_text(encoding="utf-8")
    )

    if (
        first["status"] != "success"
        or first["verified_files"] != first["total_python_files"]
        or first["failed_files"] != 0
        or len(first["files"]) != first["total_python_files"]
    ):
        raise ValueError("STEP 36 manifest incomplete")

    candidates = []

    for path in step37_root.glob("step37_*/manifest.json"):
        info = json.loads(path.read_text(encoding="utf-8"))

        if (
            info.get("status") == "success"
            and info.get("source_snapshot") == str(snapshot)
            and info.get("source_commit") == first["commit_sha"]
            and info.get("verified_files") == first["total_python_files"]
            and info.get("failed_files") == 0
        ):
            candidates.append((path, info))

    if not candidates:
        raise ValueError(
            "STEP 37 verified manifest not found"
        )

    candidates.sort(key=lambda pair: pair[0].stat().st_mtime)
    step37_path, second = candidates[-1]

    original_entries = {
        entry["path"]: entry
        for entry in first["files"]
    }
    segmented_entries = {
        entry["path"]: entry
        for entry in second["files"]
    }

    if (
        len(original_entries) != first["total_python_files"]
        or len(segmented_entries) != first["total_python_files"]
        or original_entries.keys() != segmented_entries.keys()
    ):
        raise ValueError("Source file inventory mismatch")

    sources = {}

    for path, original in original_entries.items():
        if original["status"] != "verified":
            raise ValueError(f"Unverified original: {path}")

        parts = safe_relative(path)
        source_file = (snapshot / "source").joinpath(*parts)
        data = source_file.read_bytes()

        if digest(data) != original["sha256"]:
            raise ValueError(f"Source hash mismatch: {path}")

        entry = segmented_entries[path]

        if entry["status"] != "verified":
            raise ValueError(f"Unverified segments: {path}")

        segments = entry["segments"]
        reconstructed = []
        next_line = 1

        for segment in segments:
            if segment["start_line"] != next_line:
                raise ValueError(f"Line range gap: {path}")

            next_line = segment["end_line"] + 1
            relative = PurePosixPath(segment["part"])

            if (
                relative.is_absolute()
                or any(p in ("", ".", "..") for p in segment["part"].split("/"))
                or "\\" in segment["part"]
            ):
                raise ValueError("Unsafe segment path")

            part_file = step37_path.parent.joinpath(*relative.parts)
            chunk = part_file.read_bytes()

            if digest(chunk) != segment["sha256"]:
                raise ValueError(f"Segment hash mismatch: {path}")

            if len(chunk.splitlines()) != segment["line_count"]:
                raise ValueError(f"Segment line mismatch: {path}")

            reconstructed.append(chunk)

        if b"".join(reconstructed) != data:
            raise ValueError(f"Reconstruction mismatch: {path}")

        sources[path] = data

    return sources, first["commit_sha"], step37_path


def load_ast(source):
    return ast.parse(source)


def make_index(sources):
    parsed = {}
    definitions = {}
    imports = {}

    for path, data in sources.items():
        name = module_name(path)
        text = data.decode("utf-8-sig")
        tree = load_ast(text)

        parsed[path] = tree
        mapping = {}
        is_package = path.endswith("/__init__.py")

        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                full_name = f"{name}.{node.name}"

                definitions[full_name] = {
                    "path": path,
                    "line": node.lineno,
                    "node": node,
                }

            elif isinstance(node, ast.ImportFrom):
                target_module = resolve_import(
                    name, is_package, node
                )

                for alias in node.names:
                    if alias.name == "*":
                        continue

                    mapping[alias.asname or alias.name] = (
                        f"{target_module}.{alias.name}"
                    )

            elif isinstance(node, ast.Import):
                for alias in node.names:
                    mapping[alias.asname or alias.name.split(".")[0]] = (
                        alias.name if alias.asname else alias.name.split(".")[0]
                    )

        imports[path] = mapping

    return parsed, definitions, imports


def call_name(node):
    if isinstance(node, ast.Name):
        return node.id

    if isinstance(node, ast.Attribute):
        base = call_name(node.value)
        return f"{base}.{node.attr}" if base else node.attr

    return None


class CallCollector(ast.NodeVisitor):
    def __init__(self):
        self.calls = []
        self.conditions = []
        self.receiver = None

    def visit_FunctionDef(self, node):
        # Nested function bodies are not attributed to outer functions.
        return

    def visit_AsyncFunctionDef(self, node):
        return

    def visit_Lambda(self, node):
        return

    def visit_ClassDef(self, node):
        return

    def visit_If(self, node):
        self.visit(node.test)
        condition = ast.unparse(node.test)

        self.conditions.append({
            "line": node.lineno,
            "condition": condition,
            "branch": "true",
        })

        for statement in node.body:
            self.visit(statement)

        self.conditions.pop()

        self.conditions.append({
            "line": node.lineno,
            "condition": condition,
            "branch": "false",
        })

        for statement in node.orelse:
            self.visit(statement)

        self.conditions.pop()

    def visit_Assign(self, node):
        old = self.receiver
        self.receiver = ", ".join(
            ast.unparse(target) for target in node.targets
        )
        self.visit(node.value)
        self.receiver = old

    def visit_AnnAssign(self, node):
        old = self.receiver
        self.receiver = ast.unparse(node.target)

        if node.value:
            self.visit(node.value)

        self.receiver = old

    def visit_Return(self, node):
        old = self.receiver
        self.receiver = "return"

        if node.value:
            self.visit(node.value)

        self.receiver = old

    def visit_Call(self, node):
        self.calls.append({
            "line": node.lineno,
            "call": call_name(node.func),
            "args": [ast.unparse(a) for a in node.args],
            "kwargs": {
                (k.arg or "**"): ast.unparse(k.value)
                for k in node.keywords
            },
            "received_in": self.receiver,
            "branches": list(self.conditions),
        })

        self.generic_visit(node)


def resolve_target(path, called, definitions, imports):
    if not called:
        return None

    name = module_name(path)
    mapping = imports[path]
    parts = called.split(".")
    first = parts[0]

    if first in mapping:
        candidate = ".".join(
            [mapping[first]] + parts[1:]
        )

    elif len(parts) == 1:
        candidate = f"{name}.{called}"

    else:
        # self.method() and dynamic object methods are not
        # assumed to resolve to a repository function.
        return None

    return candidate if candidate in definitions else None


def analyze_sources(sources):
    parsed, definitions, imports = make_index(sources)
    result = []
    unresolved = []

    for path, tree in parsed.items():
        name = module_name(path)

        for node in tree.body:
            if not isinstance(
                node, (ast.FunctionDef, ast.AsyncFunctionDef)
            ):
                continue

            caller = f"{name}.{node.name}"
            collector = CallCollector()

            for statement in node.body:
                collector.visit(statement)

            for call in collector.calls:
                callee = resolve_target(
                    path,
                    call["call"],
                    definitions,
                    imports
                )

                item = {
                    "caller": caller,
                    "caller_file": path,
                    "call_line": call["line"],
                    "expression": call["call"],
                    "arguments": call["args"],
                    "keyword_arguments": call["kwargs"],
                    "received_in": call["received_in"],
                    "conditional_context": call["branches"],
                    "target": callee,
                    "resolution": (
                        "static_direct"
                        if callee else "unresolved_or_external"
                    ),
                }

                if callee:
                    item["target_file"] = definitions[callee]["path"]
                    item["target_definition_line"] = (
                        definitions[callee]["line"]
                    )
                    result.append(item)
                else:
                    unresolved.append(item)

    return {
        "functions": len(definitions),
        "resolved_calls": result,
        "other_calls": unresolved,
    }


def main(snapshot):
    sources, commit, step37_path = load_verified_sources(
        snapshot
    )
    analysis = analyze_sources(sources)

    report = {
        "step": 38,
        "source_commit": commit,
        "step37_manifest": str(step37_path.resolve()),
        "verified_source_files": len(sources),
        "status": "success",
        **analysis,
        "limitations": [
            "Top-level Python functions are analyzed.",
            "Class methods and nested function bodies are not indexed.",
            "Only statically identifiable direct targets are resolved.",
            "Runtime behavior and dynamic dispatch are not verified.",
            "Conditional branches indicate syntax, not executed paths.",
        ],
    }

    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    name = f"step38_{uuid.uuid4().hex[:12]}.json"
    output = OUTPUT_ROOT / name

    with output.open("x", encoding="utf-8") as file:
        json.dump(report, file, ensure_ascii=False, indent=2)

    print("=== STEP 38 STATIC CALL GRAPH ===")
    print("COMMIT:", commit)
    print("FILES:", len(sources))
    print("FUNCTIONS:", report["functions"])
    print("RESOLVED CALLS:", len(report["resolved_calls"]))
    print("OTHER CALLS:", len(report["other_calls"]))

    for item in report["resolved_calls"]:
        print()
        print("CALLER:", item["caller"])
        print("LINE:", item["caller_file"], item["call_line"])
        print("TARGET:", item["target"])
        print("ARGS:", item["arguments"])
        print("KWARGS:", item["keyword_arguments"])
        print("RESULT RECEIVED IN:", item["received_in"])
        print("BRANCHES:", item["conditional_context"])

    print()
    print("NOTE: Other calls are recorded in the JSON report.")
    print("STATUS:", report["status"])
    print("REPORT:", output.resolve())
    print("SUCCESS: STEP 38 LIVE VERIFIED")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python -m app.agent.static_call_graph SNAPSHOT")
        sys.exit(2)

    try:
        main(Path(sys.argv[1]))
    except Exception as error:
        print("STATUS: failed")
        print("ERROR:", error)
        sys.exit(1)
