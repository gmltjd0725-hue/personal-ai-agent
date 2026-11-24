import ast
import hashlib
import io
import json
import sys
import tokenize
import uuid

from pathlib import Path, PurePosixPath


OUTPUT_ROOT = Path("data/code_segments")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def safe_parts(path):
    parts = PurePosixPath(path).parts

    if (
        not parts
        or "\\" in path
        or path.startswith("/")
        or any(p in ("", ".", "..") for p in path.split("/"))
        or not path.endswith(".py")
    ):
        raise ValueError(f"Invalid file path: {path}")

    return parts


def decode_python(data):
    encoding, _ = tokenize.detect_encoding(
        io.BytesIO(data).readline
    )
    return data.decode(encoding)


def boundaries_for_source(source, total_lines):
    tree = ast.parse(source)
    boundaries = {1, total_lines + 1}
    labels = {}

    def add(number, label):
        if 1 <= number <= total_lines:
            boundaries.add(number)
            labels.setdefault(number, label)

    for node in ast.walk(tree):
        if isinstance(node, (
            ast.FunctionDef,
            ast.AsyncFunctionDef,
        )):
            start = min(
                [node.lineno] +
                [d.lineno for d in node.decorator_list]
            )
            add(start, f"function:{node.name}")

            for statement in node.body:
                add(
                    statement.lineno,
                    type(statement).__name__
                )

        elif isinstance(node, ast.ClassDef):
            start = min(
                [node.lineno] +
                [d.lineno for d in node.decorator_list]
            )
            add(start, f"class:{node.name}")

        elif node in tree.body:
            if hasattr(node, "lineno"):
                add(
                    node.lineno,
                    type(node).__name__
                )

    return sorted(boundaries), labels


def split_source(data):
    source = decode_python(data)
    lines = data.splitlines(keepends=True)
    total = len(lines)

    boundaries, labels = boundaries_for_source(
        source, total
    )

    segments = []

    for start, next_start in zip(
        boundaries,
        boundaries[1:]
    ):
        end = next_start - 1

        if start > end:
            continue

        content = b"".join(
            lines[start - 1:end]
        )

        segments.append({
            "start_line": start,
            "end_line": end,
            "line_count": end - start + 1,
            "kind": labels.get(start, "context"),
            "oversized": (end - start + 1) > 40,
            "content": content,
        })

    rebuilt = b"".join(
        item["content"]
        for item in segments
    )

    if rebuilt != data:
        raise ValueError(
            "Segment reconstruction mismatch"
        )

    return segments


def run(snapshot):
    manifest_path = snapshot / "manifest.json"
    manifest = json.loads(
        manifest_path.read_text(encoding="utf-8")
    )

    if manifest.get("status") != "success":
        raise ValueError(
            "STEP 36 snapshot is not verified"
        )

    entries = manifest["files"]
    expected = manifest["total_python_files"]

    if (
        len(entries) != expected
        or manifest["verified_files"] != expected
        or manifest["failed_files"] != 0
    ):
        raise ValueError(
            "STEP 36 manifest count mismatch"
        )

    run_id = "step37_" + uuid.uuid4().hex[:12]
    output = OUTPUT_ROOT / run_id
    output.mkdir(parents=True, exist_ok=False)

    report = {
        "step": 37,
        "source_snapshot": str(snapshot.resolve()),
        "source_commit": manifest["commit_sha"],
        "expected_files": expected,
        "verified_files": 0,
        "failed_files": 0,
        "total_segments": 0,
        "oversized_segments": 0,
        "status": "running",
        "files": [],
    }

    seen = set()

    for index, entry in enumerate(entries, 1):
        path = entry["path"]

        print(
            f"[{index}/{expected}] {path}",
            flush=True
        )

        result = {
            "path": path,
            "status": "failed",
            "segments": [],
        }

        try:
            if path in seen:
                raise ValueError("Duplicate file")

            seen.add(path)

            if entry["status"] != "verified":
                raise ValueError(
                    "Unverified source entry"
                )

            parts = safe_parts(path)
            source_file = (
                snapshot / "source"
            ).joinpath(*parts)

            data = source_file.read_bytes()

            if digest(data) != entry["sha256"]:
                raise ValueError(
                    "Original SHA-256 mismatch"
                )

            segments = split_source(data)

            destination = (
                output / "units"
            ).joinpath(*parts)

            destination.mkdir(
                parents=True,
                exist_ok=True
            )

            rebuilt = []

            for number, segment in enumerate(
                segments, 1
            ):
                filename = f"{number:04d}.part"
                target = destination / filename

                with target.open("xb") as file:
                    file.write(segment["content"])

                saved = target.read_bytes()
                rebuilt.append(saved)

                result["segments"].append({
                    "part": str(
                        target.relative_to(output)
                    ).replace("\\", "/"),
                    "start_line": segment["start_line"],
                    "end_line": segment["end_line"],
                    "line_count": segment["line_count"],
                    "kind": segment["kind"],
                    "oversized": segment["oversized"],
                    "sha256": digest(saved),
                })

                if segment["oversized"]:
                    report["oversized_segments"] += 1

            if b"".join(rebuilt) != data:
                raise ValueError(
                    "Saved segments differ from source"
                )

            result["status"] = "verified"
            result["source_sha256"] = digest(data)
            report["verified_files"] += 1
            report["total_segments"] += len(segments)

        except Exception as error:
            result["error"] = str(error)
            report["failed_files"] += 1

        report["files"].append(result)

    report["status"] = (
        "success"
        if report["verified_files"] == expected
        and report["failed_files"] == 0
        else "partial"
    )

    report_path = output / "manifest.json"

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
    if len(sys.argv) != 2:
        print(
            "Usage: python -m app.agent.source_segmenter "
            "<snapshot-directory>"
        )
        return 2

    try:
        report, path = run(Path(sys.argv[1]))
    except Exception as error:
        print("STATUS: failed")
        print("ERROR:", error)
        return 1

    print("\n=== STEP 37 VERIFICATION ===")
    print("FILES:", report["expected_files"])
    print("VERIFIED:", report["verified_files"])
    print("FAILED:", report["failed_files"])
    print("SEGMENTS:", report["total_segments"])
    print(
        "OVERSIZED SEGMENTS:",
        report["oversized_segments"]
    )
    print("STATUS:", report["status"])
    print("MANIFEST:", path.resolve())

    if report["status"] != "success":
        return 1

    print("SUCCESS: STEP 37 LIVE VERIFIED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
