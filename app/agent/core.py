import json
import httpx
from app.tools.registry import register_tool, execute_tool
from app.tools.file_tools import list_workspace_files, read_workspace_file

OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
MODEL_NAME = "qwen2.5:1.5b"


def calculator(a: float, b: float) -> float:
    return a + b


register_tool("calculator", calculator)
register_tool("list_workspace_files", list_workspace_files)
register_tool("read_workspace_file", read_workspace_file)

TOOL_SCHEMA = [{
    "type": "function",
    "function": {
        "name": "calculator",
        "description": "Add two numbers and return the sum.",
        "parameters": {
            "type": "object",
            "properties": {
                "a": {"type": "number"},
                "b": {"type": "number"}
            },
            "required": ["a", "b"]
        }
    }
}]


TOOL_SCHEMA.append({
    "type": "function",
    "function": {
        "name": "list_workspace_files",
        "description": "List files in the permitted workspace directory.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": []
        }
    }
})


TOOL_SCHEMA.append({
    "type": "function",
    "function": {
        "name": "read_workspace_file",
        "description": (
            "Read the contents of a text file inside the permitted workspace. "
            "Use this when the user asks what a file contains."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "filename": {
                    "type": "string",
                    "description": "Relative file path, for example test.txt"
                }
            },
            "required": ["filename"]
        }
    }
})


async def run_agent(user_message: str) -> dict:
    messages = [
        {
            "role": "system",
            "content": (
                "You are a helpful AI agent. "
                "For arithmetic requests, call the calculator tool. "
                "Never invent tool results. "
                "Answer the user in Korean."
            )
        },
        {"role": "user", "content": user_message}
    ]

    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(
            OLLAMA_URL,
            json={
                "model": MODEL_NAME,
                "messages": messages,
                "tools": TOOL_SCHEMA,
                "options": {"temperature": 0},
                "stream": False
            }
        )
        response.raise_for_status()
        assistant_message = response.json()["message"]

        tool_calls = assistant_message.get("tool_calls", [])

        if not tool_calls:
            return {
                "response": assistant_message.get("content", ""),
                "tool_used": None,
                "tool_result": None
            }

        messages.append(assistant_message)
        executed = []
        # RUNTIME_EVIDENCE_V1
        from app.agent.runtime_evidence import capture_tool_evidence
        _runtime_evidence = []

        for call in tool_calls:
            function = call["function"]
            name = function["name"]
            arguments = function["arguments"]

            if isinstance(arguments, str):
                arguments = json.loads(arguments)

            if name == "read_workspace_file":
                return {
                    "response": (
                        "파일 읽기 승인이 필요합니다. "
                        "승인 계획을 작성한 후 보호된 실행기를 사용하세요."
                    ),
                    "tool_used": None,
                    "tool_result": None,
                    "pending_tool": {
                        "name": name,
                        "arguments": arguments,
                    },
                }

            try:
                result = execute_tool(name, **arguments)
                _runtime_evidence.extend(
                    capture_tool_evidence(name, arguments, result)
                )
            except (PermissionError, ValueError, TypeError) as exc:
                return {
                    "response": f"도구 실행 차단: {exc}",
                    "tool_used": None,
                    "tool_result": None,
                }
            executed.append({"name": name, "result": result})

            messages.append({
                "role": "tool",
                "tool_name": name,
                "content": str(result)
            })

        response = await client.post(
            OLLAMA_URL,
            json={
                "model": MODEL_NAME,
                "messages": messages,
                "options": {"temperature": 0},
                "stream": False
            }
        )
        response.raise_for_status()
        final_message = response.json()["message"]

    return {
        "response": final_message.get("content", ""),
        "tool_used": executed[0]["name"],
        "tool_result": executed[0]["result"],
        "evidence_manifest": _runtime_evidence,
    }
