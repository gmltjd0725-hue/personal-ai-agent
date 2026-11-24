from collections.abc import Callable
from typing import Any

TOOLS: dict[str, Callable[..., Any]] = {}


def register_tool(name: str, func: Callable[..., Any]) -> None:
    if name in TOOLS:
        raise ValueError(f"이미 등록된 도구: {name}")
    TOOLS[name] = func


def list_tools() -> list[str]:
    return list(TOOLS.keys())


def execute_tool(name: str, **kwargs: Any) -> Any:
    if name not in TOOLS:
        raise ValueError(f"등록되지 않은 도구: {name}")

    if name not in {"calculator", "list_workspace_files"}:
        raise PermissionError(
            f"Approval required or tool not permitted: {name}"
        )

    return TOOLS[name](**kwargs)
