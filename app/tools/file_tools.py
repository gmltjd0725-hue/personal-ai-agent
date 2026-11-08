from pathlib import Path

WORKSPACE = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "workspace"
).resolve()


def list_workspace_files() -> list[str]:
    """Return files inside the permitted workspace."""

    return sorted(
        str(path.relative_to(WORKSPACE))
        for path in WORKSPACE.rglob("*")
        if path.is_file() and not path.is_symlink()
    )


def read_workspace_file(filename: str) -> str:
    """Read a UTF-8 text file in the permitted workspace."""

    if not filename or not isinstance(filename, str):
        raise ValueError("Invalid filename")

    target = WORKSPACE / filename

    # Reject symlinks and parent-directory traversal
    if any(part == ".." for part in Path(filename).parts):
        raise ValueError("Parent traversal is not allowed")

    if target.is_symlink():
        raise ValueError("Symbolic links are not allowed")

    target = target.resolve()
    if not target.is_relative_to(WORKSPACE):
        raise ValueError("Access outside workspace is denied")

    if not target.is_file():
        raise FileNotFoundError(filename)

    if target.stat().st_size > 1024 * 1024:
        raise ValueError("File exceeds 1 MB limit")

    return target.read_text(encoding="utf-8")
