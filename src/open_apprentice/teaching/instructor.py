"""The Instructor agent on an assignment attempt (FEATURE-023, Q-037..Q-039)."""

from __future__ import annotations

from open_apprentice.agents.models import JsonObject
from open_apprentice.assignments.models import (
    Assignment,
    AssignmentInstance,
    EventType,
)
from open_apprentice.competency.models import AssistanceLevel
from open_apprentice.providers.models import JsonValue

INSTRUCTOR_ID = "instructor"
AI_SOURCE = "ai_provider"
# Q-038: the first replies are conceptual guidance, later ones guided
# troubleshooting. The number is the implementer's default (FEATURE-023).
A2_REPLIES = 2
LEVEL_NAMES = {
    AssistanceLevel.A2: "A2, conceptual guidance",
    AssistanceLevel.A3: "A3, guided troubleshooting",
}


def ai_replies(instance: AssignmentInstance) -> int:
    """Instructor replies already given in the current attempt."""
    return sum(
        1
        for event in instance.current_attempt.events
        if event.event_type == EventType.HINT_PROVIDED
        and event.assistance_source == AI_SOURCE
    )


def tutoring_level(instance: AssignmentInstance) -> AssistanceLevel:
    """The level the next reply is recorded at; set here, not by the AI."""
    return (
        AssistanceLevel.A2 if ai_replies(instance) < A2_REPLIES else AssistanceLevel.A3
    )


def instructor_inputs(
    assignment: Assignment, instance: AssignmentInstance, level: AssistanceLevel
) -> JsonObject:
    hints: list[JsonValue] = [
        {"level": event.assistance_level.value, "hint": event.detail}
        for event in instance.current_attempt.events
        if event.event_type == EventType.HINT_PROVIDED
        and event.detail
        and event.assistance_level is not None
        and event.assistance_level != AssistanceLevel.A4
    ]
    return {
        "assignment": {
            "title": assignment.title,
            "description": assignment.description,
            "language": assignment.language_id,
            "language_version": assignment.language_version,
            "instructions": list(assignment.instructions),
            "constraints": list(assignment.constraints),
            "acceptance_criteria": list(assignment.acceptance_criteria),
        },
        "hints_given": hints,
        "assistance_level": level.value,
    }


def guidance_text(reply: JsonValue) -> str:
    """The reply as the learner reads it, and as it is recorded."""
    if not isinstance(reply, dict):
        return str(reply)
    lines = [str(reply.get("explanation", "")).strip()]
    questions = reply.get("guiding_questions")
    if isinstance(questions, list) and questions:
        lines.append("")
        lines.append("Questions to consider:")
        lines.extend(f"- {item}" for item in questions)
    lines.append("")
    lines.append(f"Next step: {str(reply.get('next_step', '')).strip()}")
    return "\n".join(lines)
