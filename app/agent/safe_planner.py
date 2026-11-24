from app.agent.ollama_planner import create_task_plan
from app.agent.plan_validator import validate_task_plan
from app.agent.task_plan import PlanStatus, TaskPlan


async def create_validated_plan(user_message: str) -> TaskPlan:
    plan = await create_task_plan(user_message)
    result = validate_task_plan(plan)

    if not result.valid:
        plan.status = PlanStatus.NEEDS_CLARIFICATION

        if not plan.clarification_question:
            plan.clarification_question = (
                "The plan needs clarification: "
                + "; ".join(result.errors)
            )

    return plan
