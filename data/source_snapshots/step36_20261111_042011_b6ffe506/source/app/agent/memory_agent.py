import httpx

from app.agent.core import (
    run_agent,
    OLLAMA_URL,
    MODEL_NAME
)
from app.memory.database import (
    save_task,
    get_recent_tasks
)


async def run_agent_with_memory(user_message: str) -> dict:
    history = get_recent_tasks(limit=5)

    if history:
        history_text = "\n".join(
            f"User: {item['user_message']}\n"
            f"Agent: {item['agent_response']}"
            for item in reversed(history)
        )
    else:
        history_text = "No previous tasks."

    memory_request = (
        "Answer the user's question using previous task records "
        "when relevant. Do not invent missing history. "
        "Respond in Korean.\n\n"
        f"Previous tasks:\n{history_text}\n\n"
        f"Current user question:\n{user_message}"
    )

    # Test whether the question explicitly asks about past activity.
    memory_keywords = (
        "previous", "before", "last time", "remember",
        "\uc774\uc804", "\uc9c0\ub09c", "\uae30\uc5b5", "\uacfc\uac70"
    )

    is_memory_question = any(
        keyword in user_message.lower()
        for keyword in memory_keywords
    )

    if is_memory_question:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                OLLAMA_URL,
                json={
                    "model": MODEL_NAME,
                    "messages": [
                        {"role": "user", "content": memory_request}
                    ],
                    "stream": False
                }
            )
            response.raise_for_status()
            answer = response.json()["message"]["content"]

        result = {
            "response": answer,
            "tool_used": None,
            "tool_result": None
        }
    else:
        result = await run_agent(user_message)

    task_id = save_task(
        user_message=user_message,
        agent_response=result["response"],
        tool_used=result["tool_used"],
        tool_result=(
            str(result["tool_result"])
            if result["tool_result"] is not None else None
        )
    )

    return {**result, "task_id": task_id}
