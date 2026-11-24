from dataclasses import dataclass, field
from enum import Enum


class PlanStatus(str, Enum):
    DRAFT = "draft"
    NEEDS_CLARIFICATION = "needs_clarification"
    AWAITING_APPROVAL = "awaiting_approval"
    APPROVED = "approved"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class TaskStep:
    step_id: int
    description: str
    tool_name: str | None = None
    requires_approval: bool = False


@dataclass
class TaskPlan:
    user_request: str
    objective: str
    steps: list[TaskStep] = field(default_factory=list)
    status: PlanStatus = PlanStatus.DRAFT
    clarification_question: str | None = None

    def validate(self) -> None:
        if not self.user_request.strip():
            raise ValueError("User request cannot be empty")

        if not self.objective.strip():
            raise ValueError("Objective cannot be empty")

        if self.status == PlanStatus.NEEDS_CLARIFICATION:
            if not self.clarification_question:
                raise ValueError("Clarification question is required")
