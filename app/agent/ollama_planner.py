import json

import httpx

from app.agent.task_plan import TaskPlan, TaskStep, PlanStatus


SYSTEM_PROMPT = """
You are a safe task planner for a personal AI agent.

Rules:
1. Convert user requests into a structured plan.
2. Never execute any operation.
3. Never invent missing target files, URLs, or parameters.
4. If a request is ambiguous, set needs_clarification to true.
5. State-changing operations require user approval.
6. Return only a JSON object.

JSON format:
{
  "objective": "string",
  "needs_clarification": false,
  "clarification_question": null,
  "steps": [
    {
      "description": "string",
      "tool_name": null,
      "requires_approval": true
    }
  ]
}

Use tool_name null unless the exact tool is known.
"""


async def create_task_plan(
    user_message: str,
    model: str = "qwen2.5:1.5b",
) -> TaskPlan:

    if not user_message.strip():
        raise ValueError("User request cannot be empty")

    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(
            "http://127.0.0.1:11434/api/chat",
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_message},
                ],
                "format": "json",
                "stream": False,
                "options": {"temperature": 0},
            },
        )
        response.raise_for_status()

    content = response.json()["message"]["content"]

    try:
        data = json.loads(content)
    except (json.JSONDecodeError, TypeError) as exc:
        raise ValueError("Invalid planner JSON response") from exc

    if not isinstance(data, dict):
        raise ValueError("Planner response must be an object")

    if not isinstance(data.get("objective"), str):
        raise ValueError("Planner objective must be a string")

    if not isinstance(data.get("needs_clarification"), bool):
        raise ValueError("Invalid clarification value")

    raw_steps = data.get("steps", [])

    if not isinstance(raw_steps, list) or len(raw_steps) > 10:
        raise ValueError("Invalid planner steps")

    steps = []

    for index, item in enumerate(raw_steps, start=1):
        if not isinstance(item, dict):
            raise ValueError("Invalid step")

        description = item.get("description")
        approval = item.get("requires_approval")

        if not isinstance(description, str) or not description.strip():
            raise ValueError("Invalid step description")

        if not isinstance(approval, bool):
            raise ValueError("Invalid approval field")

        # Treat all proposed operations as requiring approval.
        steps.append(
            TaskStep(
                step_id=index,
                description=description,
                tool_name=None,
                requires_approval=True,
            )
        )

    needs_clarification = data["needs_clarification"]

    # Empty plans must never proceed to approval.
    if not steps:
        needs_clarification = True
        data["clarification_question"] = (
            "The task plan contains no executable steps. "
            "Please specify the target and intended operation."
        )

    if needs_clarification:
        question = data.get("clarification_question")
        if not isinstance(question, str) or not question.strip():
            question = "Please clarify the intended operation and target."

        status = PlanStatus.NEEDS_CLARIFICATION
    else:
        question = None
        status = PlanStatus.AWAITING_APPROVAL

    plan = TaskPlan(
        user_request=user_message,
        objective=data["objective"],
        steps=steps,
        status=status,
        clarification_question=question,
    )

    plan.validate()
    return plan

