from dataclasses import dataclass

from app.agent.task_plan import TaskPlan, PlanStatus


@dataclass
class ValidationResult:
    valid: bool
    errors: list[str]


def validate_task_plan(plan: TaskPlan) -> ValidationResult:
    errors = []

    if not plan.objective.strip():
        errors.append("Missing objective")

    if not plan.steps:
        errors.append("Task plan has no steps")

    for step in plan.steps:
        if not step.description.strip():
            errors.append(
                f"Step {step.step_id} has no description"
            )

        if not step.requires_approval:
            errors.append(
                f"Step {step.step_id} is not approval-protected"
            )

    if plan.status == PlanStatus.NEEDS_CLARIFICATION:
        errors.append("User clarification is required")

    return ValidationResult(
        valid=len(errors) == 0,
        errors=errors,
    )
